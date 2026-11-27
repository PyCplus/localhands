"""Canonical Skill Mission prerequisites and read-only material alternatives."""
import copy
import hashlib
import json
from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select, update

from .campaign_status import is_closed
from .db import Contribution, Membership, Project, ResourcePublication, SessionLocal, mission_organization_approved, public_opportunity, resource_map_available
from .inventory import FRESHNESS, supply_quantities
from .kits import projection as kit_projection


def links(project):
    return [row for row in project.state.get('preparation_links', {}).get('links', []) if row['status'] == 'active']


def source_ids(project):
    return sorted({row['project_id'] for row in links(project)})


def supported(project):
    s = project.state
    return not any(s.get(key) for key in ('demo', 'microtask', 'help_request', 'equipment_asset'))


def viewable(db, project, user):
    return bool(project and supported(project) and (public_opportunity(db, project) or user and db.get(Membership, (project.id, user.id))))


def source_evidence(db, project, viewer_id=None, instant=None):
    """Bounded joins; never return volunteer names, private submissions or transcripts."""
    instant = instant or datetime.now(timezone.utc)
    ids = source_ids(project)
    sources = {p.id: p for p in db.scalars(select(Project).where(Project.id.in_(ids)))} if ids else {}
    records = list(db.scalars(select(Contribution).where(Contribution.project_id.in_(ids)))) if ids else []
    publications = {p.project_id: p for p in db.scalars(select(ResourcePublication).where(ResourcePublication.project_id.in_(ids)))} if ids and resource_map_available(db) else {}
    reviewed = mission_organization_approved(db, project.owner_id) if ids else False
    result = []
    for link in links(project):
        source = sources.get(link['project_id'])
        s = source.state if source else {}
        valid = bool(source and source.owner_id == project.owner_id and s.get('microtask') and not s.get('demo'))
        published = valid and public_opportunity(db, source) and reviewed
        publication = publications.get(link['project_id'])
        stale = bool(publication and (datetime.fromisoformat(publication.expires_at) <= instant or instant - datetime.fromisoformat(publication.confirmed_at) > FRESHNESS))
        abandoned = (s.get('outcome_reviews', {}).get('history') or [{}])[-1].get('decision') == 'abandoned'
        available = bool(published and not stale and not abandoned)
        needed = sum(r['slots'] for r in s.get('roles', [])) if valid else 1
        needed = max(1, needed)
        accepted = verified = 0
        if available:
            for role in s['roles']:
                signups = [r for r in s['role_signups'] if r['role_id'] == role['id']]
                accepted += min(role['slots'], sum(r['status'] in {'confirmed', 'attended'} for r in signups))
                verified += min(role['slots'], sum(r['status'] == 'attended' and s.get('mission_work', {}).get(r['id'], {}).get('status') == 'verified' and
                    any(c.source_key == f"mission:{source.id}:{r['id']}" and c.minutes >= 15 for c in records) for r in signups))
        complete = available and verified >= needed
        owner = project.owner_id == viewer_id
        visible = bool(published or owner and valid)
        detail = f'{verified} of {needed} deliverables verified · {accepted} places accepted' if available else 'The host needs to review or republish this preparation mission.'
        result.append(dict(id='preparation:' + link['id'], title=s.get('title') if visible else 'Preparation needs host review',
            source_project_id=source.id if visible else None, source_revision=source.revision if owner and source else None,
            needed=needed, committed=accepted, fulfilled=verified, status='complete' if complete else 'covered' if accepted >= needed and available else 'blocked',
            available=available, complete=complete, blocks_kits=link['blocks_kits'], reason=link['reason'], detail=detail))
    return result


def evidence_references(db, project):
    ids=source_ids(project)
    sources={p.id:p for p in db.scalars(select(Project).where(Project.id.in_(ids)))} if ids else {}
    records=list(db.scalars(select(Contribution).where(Contribution.project_id.in_(ids)))) if ids else []
    result=[]
    for row in source_evidence(db,project,project.owner_id):
        ref={key:row[key] for key in ('id','source_project_id','source_revision','needed','committed','fulfilled','status','blocks_kits')}
        source=sources.get(row['source_project_id'])
        if source:
            s=source.state
            evidence={key:s.get(key) for key in ('title','goal','roles','microtask')}
            evidence['participation']=[[r['id'],r['role_id'],r['status'],r.get('verified_minutes')] for r in s['role_signups']]
            evidence['reviews']={key:value.get('status') for key,value in s.get('mission_work',{}).items()}
            evidence['records']=sorted((c.id,c.minutes,c.recorded_by) for c in records if c.project_id==source.id)
            ref['source_fingerprint']=hashlib.sha256(json.dumps(evidence,sort_keys=True).encode()).hexdigest()
        result.append(ref)
    return result


def lock_sources_and_parent(db, project, revision, *, equipment=False):
    assets = {p['asset_id'] for p in project.state.get('supply_pledges', []) if p.get('asset_id')} if equipment else set()
    # Sources cannot be parent campaigns: only leaf Skill Missions are linkable.
    for identifier in [*sorted(assets | set(source_ids(project))), project.id]:
        db.execute(update(Project).where(Project.id == identifier).values(revision=Project.revision))
    db.refresh(project)
    if project.revision != revision:
        raise HTTPException(409, 'This effort changed. Refresh and review its preparation again.')


def require_kit_preparation(db, project, revision):
    from .partner_coordination import partner_evidence
    has_partner_gate = any(row.get('blocks_kits') and row.get('status') in {'invited', 'active', 'revoked'}
                           for row in (project.state or {}).get('partner_links', {}).get('links', []))
    if not any(row['blocks_kits'] for row in links(project)) and not has_partner_gate:
        return
    lock_sources_and_parent(db, project, revision)
    if any(row['blocks_kits'] and not row['complete'] for row in source_evidence(db, project, project.owner_id)):
        raise HTTPException(409, 'Finish and verify the linked preparation missions before reserving or verifying kits. Open Mission Control for the blockers.')
    partners = partner_evidence(db, project, project.owner_id)
    if any(row['blocks_kits'] and (row['status'] != 'active' or not row['available'] or row['verified_count'] < row['needed_count']) for row in partners):
        raise HTTPException(409, 'Complete and verify the blocking partner coordination dependency before reserving or verifying kits.')


def kit_scenario(state, supply_id=None, quantity=0, target=None):
    kit = kit_projection(state)
    if not kit:
        raise HTTPException(404, 'Set a kit recipe before previewing material alternatives.')
    floor = max(1, kit['assembled'] + kit['reserved'])
    target = kit['target'] if target is None else target
    if not floor <= target <= kit['target']:
        raise HTTPException(422, 'Preview a target between existing verified/reserved kits and the current target.')
    parts = kit['parts']
    chosen = next((p for p in parts if p['supply_id'] == supply_id), None)
    if supply_id and not chosen or not supply_id and quantity or supply_id and not quantity:
        raise HTTPException(422, 'Choose a recipe component and a positive whole quantity, or preview the target alone.')
    stock = supply_quantities(state)
    if chosen and quantity > max(0, stock[supply_id]['quantity'] - stock[supply_id]['received']):
        raise HTTPException(422, 'Preview no more than the unreceived quantity requested for this component.')
    remaining = max(0, target - kit['assembled'] - kit['reserved'])
    before = min(remaining, min(p['available'] // p['per_kit'] for p in parts))
    after = min(remaining, min((p['available'] + (quantity if p == chosen else 0)) // p['per_kit'] for p in parts))
    rows = []
    for p in parts:
        available = p['available'] + (quantity if p == chosen else 0)
        rows.append(dict(supply_id=p['supply_id'], title=p['title'], unit=p['unit'], per_kit=p['per_kit'], available=p['available'],
            preview_available=available, shortfall=max(0, remaining * p['per_kit'] - available),
            limiting=remaining > after and available // p['per_kit'] == after,
            can_pledge_quantity=stock[p['supply_id']]['available'], unreceived=max(0, stock[p['supply_id']]['quantity']-stock[p['supply_id']]['received'])))
    return dict(title=kit['title'], recipe_version=kit['version'], target=target, current_target=kit['target'], minimum_target=floor,
        assembled=kit['assembled'], reserved=kit['reserved'], buildable_now=before, buildable_after=after,
        additional_kits=after-before, material_total_now=kit['assembled']+kit['reserved']+before,
        material_total_after=kit['assembled']+kit['reserved']+after, parts=rows,
        explanation='Preview only. Received, unused and unreserved components form the baseline; offers do not. Material capacity does not verify assembly or guarantee people, preparation, transport or timing. No pledge, target, reservation or points changed.')


class PreparationAction(BaseModel):
    revision: int = Field(ge=0)
    action: Literal['link', 'remove']
    source_project_id: str | None = Field(default=None, max_length=40)
    source_revision: int | None = Field(default=None, ge=0)
    link_id: str | None = Field(default=None, max_length=50)
    reason: str = Field(min_length=10, max_length=300)
    blocks_kits: bool = False
    share_result: bool = False
    request_key: str = Field(min_length=8, max_length=100)


def install(app, current, persist, event, organizer, rate):
    @app.get('/v1/projects/{pid}/preparation')
    def preparation(pid: str, request: Request):
        with SessionLocal() as db:
            user = current(request, db); p = db.get(Project, pid)
            if not p or p.owner_id != user.id or not supported(p):
                raise HTTPException(404, 'Your community effort was not found.')
            candidates = db.scalars(select(Project).where(Project.owner_id == user.id, Project.id != pid,
                Project.state['visibility'].as_string() == 'public').order_by(Project.state['created_at'].as_string().desc()).limit(101)).all()
            selected = set(source_ids(p))
            evidence = {r['id']:r for r in source_evidence(db,p,user.id)}
            return dict(revision=p.revision, links=[{**link, 'source': evidence['preparation:'+link['id']]} for link in links(p)],
                candidates=[dict(id=c.id, revision=c.revision, title=c.state['title'], due_at=c.state['microtask']['due_at']) for c in candidates[:100]
                    if c.id not in selected and c.state.get('microtask') and not c.state.get('demo') and public_opportunity(db,c) and not is_closed(c.state)],
                pool_truncated=len(candidates)>100, can_gate_kits=bool(p.state.get('kit_program')),
                history=p.state.get('preparation_links', {}).get('history', []))

    @app.post('/v1/projects/{pid}/preparation')
    def preparation_action(pid: str, body: PreparationAction, request: Request):
        with SessionLocal() as db:
            user = current(request, db); p = db.get(Project, pid)
            if not p or not supported(p):
                raise HTTPException(404, 'Community effort not found.')
            organizer(p, user); rate(('preparation', user.id), 30)
            if len(body.reason.strip()) < 10:
                raise HTTPException(422, 'Explain the preparation or removal in at least ten characters.')
            if is_closed(p.state):
                raise HTTPException(409, 'Reopen the effort before changing preparation requirements.')
            state = copy.deepcopy(p.state)
            saved = state.setdefault('preparation_links', {'links': [], 'history': [], 'requests': {}})
            key = user.id + ':' + body.request_key
            digest = hashlib.sha256(json.dumps(body.model_dump(exclude={'revision','request_key'}), sort_keys=True).encode()).hexdigest()
            if key in saved['requests']:
                if saved['requests'][key] != digest:
                    raise HTTPException(409, 'Use a new request key for a different preparation action.')
                return {'ok':True,'revision':p.revision,'replayed':True}
            if p.revision != body.revision:
                raise HTTPException(409, 'This effort changed. Refresh before changing preparation.')
            if len(saved['history']) >= 100:
                raise HTTPException(409, 'This effort reached its preparation change limit.')
            at = datetime.now(timezone.utc).isoformat()
            if body.action == 'link':
                source = db.get(Project, body.source_project_id) if body.source_project_id else None
                if not source or source.owner_id != user.id or not source.state.get('microtask') or source.state.get('demo'):
                    raise HTTPException(404, 'Choose one of your published Skill Missions.')
                if not body.share_result or not mission_organization_approved(db,user.id,lock=True):
                    raise HTTPException(403, 'A reviewed organization must explicitly share the preparation title and result.')
                db.execute(update(Project).where(Project.id == source.id).values(revision=Project.revision)); db.refresh(source)
                if source.revision != body.source_revision or not public_opportunity(db,source) or is_closed(source.state):
                    raise HTTPException(409, 'The source changed or closed. Refresh and choose a current public Skill Mission.')
                if len(links(p)) >= 6 or source.id in source_ids(p):
                    raise HTTPException(409, 'Use up to six distinct preparation missions.')
                if body.blocks_kits and not p.state.get('kit_program'):
                    raise HTTPException(409, 'Set a kit recipe before adding an assembly prerequisite.')
                row = dict(id=str(uuid4()), project_id=source.id, reason=body.reason.strip(), blocks_kits=body.blocks_kits, status='active', at=at)
            else:
                row = next((r for r in saved['links'] if r['id'] == body.link_id and r['status'] == 'active'), None)
                if not row:
                    raise HTTPException(404, 'Preparation link not found.')
            if row['blocks_kits'] and any(a['status'] in {'reserved','verified'} for a in p.state.get('kit_program',{}).get('allocations',[])):
                raise HTTPException(409, 'Assembly prerequisites are protected once materials are reserved or kits verified.')
            if body.action == 'link':saved['links'].append(row)
            else:row.update(status='removed', removed_at=at)
            saved['history'].append(dict(link_id=row['id'], action=body.action, reason=body.reason.strip(), at=at, actor_id=user.id))
            saved['requests'][key] = digest
            event(state,user,'updated preparation requirements')
            persist(db,p,state,body.revision)
            return {'ok':True,'revision':p.revision,'link_id':row['id']}

    @app.get('/v1/projects/{pid}/kit-scenario')
    def scenario(pid: str, request: Request, supply_id: str | None = Query(default=None,max_length=100),
                 quantity: int = Query(default=0,ge=0,le=10000), target: int | None = Query(default=None,ge=1,le=1000)):
        with SessionLocal() as db:
            user=current(request,db,optional=True); p=db.get(Project,pid)
            if not viewable(db,p,user):raise HTTPException(404,'Community effort not found.')
            result=kit_scenario(p.state,supply_id,quantity,target)
            result.update(revision=p.revision, preparation=source_evidence(db,p,user.id if user else None))
            return result
    return preparation_action
