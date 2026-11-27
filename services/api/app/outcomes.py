"""Explicit host outcome reviews with reproducible evidence and correction detection."""
import copy
import hashlib
import json
from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException, Query, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select, update

from .campaign_status import is_closed
from .community_domain import CommunityDetails, Location, clone_role_config, is_internal_container, normalize
from .db import (
    CommunityPriority,
    Contribution,
    InboxMessage,
    Membership,
    PriorityProject,
    Project,
    ResourceOrganization,
    SessionLocal,
    public_opportunity,
    resource_map_available,
)
from .inventory import policy_for, supply_quantities
from .kits import projection as kit_projection
from .preparation import evidence_references, lock_sources_and_parent, source_evidence
from .partner_coordination import partner_evidence


class OutcomeReview(BaseModel):
    revision: int = Field(ge=0)
    decision: Literal['met', 'partial', 'abandoned', 'reopen']
    explanation: str = Field(min_length=10, max_length=1000)
    publish_explanation: bool = False
    request_key: str = Field(min_length=8, max_length=100)


class ResultCardPublish(BaseModel):
    revision: int = Field(ge=0)
    headline: str = Field(min_length=5, max_length=140)
    partner_comment: str = Field(default='', max_length=400)
    allow_rerun: bool = True
    request_key: str = Field(min_length=8, max_length=100)

class ResultCardUnpublish(BaseModel):
    revision: int = Field(ge=0)


class RunAgainRequest(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=100)
    target_kits: int | None = Field(default=None, ge=1, le=500, strict=True)


def comparable_snapshot(snapshot, recorded=None):
    value=copy.deepcopy(snapshot)
    legacy={r['id']:r for r in (recorded or {}).get('preparation',[])}
    for ref in value.get('preparation',[]):
        ref.pop('source_revision',None)
        if recorded is not None and ref['id'] in legacy and 'source_fingerprint' not in legacy[ref['id']]:
            ref.pop('source_fingerprint',None)
    return value


def evidence_snapshot(db, project, readiness):
    view = readiness(db, project, project.owner_id)
    records = [[c.id, c.minutes, c.attendance, c.recorded_by,
        project.state.get('service_tracking', {}).get('records', {}).get(c.source_key, {}).get('status', 'verified')]
        for c in db.scalars(select(Contribution).where(Contribution.project_id == project.id).order_by(Contribution.id))]
    snapshot = dict(requirements=[{key: row[key] for key in ('id', 'needed', 'committed', 'fulfilled', 'status')} for row in view['requirements']],
        proof=view['proof'], records=records, deadline=view['deadline'], timezone=view['timezone'])
    if references:=evidence_references(db,project):snapshot['preparation']=references
    if partner_refs:=partner_evidence(db,project,project.owner_id):
        snapshot['partner_references']=[{k:r[k] for k in ('id','partner_project_id','status','verified_count','needed_count','available','reference_hash')} for r in partner_refs]
    digest = hashlib.sha256(json.dumps(comparable_snapshot(snapshot), sort_keys=True).encode()).hexdigest()
    return view, snapshot, digest


def review_view(db, project, viewer_id, readiness):
    history = project.state.get('outcome_reviews', {}).get('history', [])
    latest = history[-1] if history else None
    owner = project.owner_id == viewer_id
    result = dict(revision=project.revision, closed=is_closed(project.state), latest=None, history=[] if owner else None)
    if latest:
        _, snapshot, _ = evidence_snapshot(db, project, readiness)
        result['latest'] = {key: latest[key] for key in ('id', 'decision', 'at')}
        result['latest'].update(needs_review=latest['decision'] != 'reopen' and comparable_snapshot(latest['snapshot']) != comparable_snapshot(snapshot,latest['snapshot']),
            explanation=latest['explanation'] if owner or latest['publish_explanation'] else '', shared=latest['publish_explanation'])
    if owner:
        result['history'] = [{key: row[key] for key in ('id', 'decision', 'at', 'explanation', 'publish_explanation', 'revision', 'snapshot')} for row in reversed(history)]
    return result


def _card_view(db, project, card: dict, readiness) -> dict:
    _, live_snapshot, _ = evidence_snapshot(db, project, readiness)
    history = (project.state.get('outcome_reviews') or {}).get('history', [])
    latest = history[-1] if history else None
    evidence_changed = comparable_snapshot(card['snapshot']) != comparable_snapshot(live_snapshot, card['snapshot'])
    reopened = bool(latest and latest.get('decision') == 'reopen')
    superseded = bool(latest and (
        latest['id'] != card['review_id'] if card.get('review_id')
        else latest['at'] > card['published_at']
    ))
    needs_review = bool(evidence_changed or reopened or superseded)
    return {
        'id': card['id'],
        'project_id': project.id,
        'title': card['title'],
        'headline': card['headline'],
        'category': card['category'],
        'locality': card['locality'],
        'organization_name': card['organization_name'],
        'published_at': card['published_at'],
        'outcome_decision': card['outcome_decision'],
        'outcome_explanation': card['outcome_explanation'],
        'original_need': card.get('original_need'),
        'offered_vs_received': card.get('offered_vs_received', []),
        'checked_outputs': card['checked_outputs'],
        'limiting_component': card.get('limiting_component', ''),
        'remaining_need': card.get('remaining_need', []),
        'partner_comment': card.get('partner_comment', ''),
        'partner_verified': card.get('partner_verified', []),
        'preparation_steps': card.get('preparation_steps', []),
        'allow_rerun': card.get('allow_rerun', True),
        'evidence_hash': card['evidence_hash'],
        'needs_review': needs_review,
        'review_flag_reason': (
            'The original effort was reopened — review updated commitments and outputs.' if reopened
            else 'The host saved a newer outcome review.' if superseded
            else 'Verified hours, receipts, or dispute records changed after publishing.' if evidence_changed
            else ''
        ),
    }


def build_result_card_payload(db, project, readiness, headline: str, partner_comment: str, allow_rerun: bool) -> dict:
    s = normalize(project.state)
    view, snapshot, evidence_hash = evidence_snapshot(db, project, readiness)
    history = (s.get('outcome_reviews') or {}).get('history', [])
    latest = history[-1] if history else None
    org = db.get(ResourceOrganization, project.owner_id) if resource_map_available(db) else None
    loc = s.get('location') or {}
    locality = ', '.join(x for x in (loc.get('venue', ''), loc.get('city', ''), loc.get('region', '')) if x)
    progress = supply_quantities(s)
    kit = kit_projection(s, progress)
    limiting = ''
    if kit and kit.get('parts'):
        bottleneck_part = next((pt for pt in kit['parts'] if pt.get('bottleneck')), None) or min(
            kit['parts'], key=lambda pt: (pt['kit_capacity'], -pt['still_needed']),
        )
        limiting = (
            f"{bottleneck_part['title']} ({bottleneck_part['received']} {bottleneck_part['unit']} received; "
            f"limited buildable capacity to {bottleneck_part['kit_capacity']} of {kit['target']} kits)"
        )
    offered_vs_received = []
    remaining_need = []
    for sup in s['supplies']:
        prog = progress.get(sup['id'], {})
        offered = int(prog.get('pledged', 0)) + int(prog.get('received', 0))
        received = int(prog.get('received', 0))
        shortfall = max(0, sup['quantity'] - received)
        offered_vs_received.append({
            'id': sup['id'],
            'title': sup['title'],
            'unit': sup['unit'],
            'kind': sup['kind'],
            'requested': sup['quantity'],
            'offered': offered,
            'received': received,
            'shortfall': shortfall,
        })
        if shortfall > 0:
            remaining_need.append(f"{shortfall} {sup['unit']} of {sup['title']}")
    priority_link = db.get(PriorityProject, project.id)
    priority = db.get(CommunityPriority, priority_link.priority_id) if priority_link else None
    original_need = (
        {'priority_id': priority.id, 'title': priority.title, 'description': priority.description[:280]}
        if priority else {'priority_id': None, 'title': s['title'], 'description': s['goal'][:280]}
    )
    attended_count = len({
        row['user_id'] for row in s['role_signups'] if row.get('status') == 'attended'
    })
    partners = partner_evidence(db, project, project.owner_id)
    partner_verified = [
        f"{row['partner_org_name']}: {row['verified_count']} of {row['needed_count']} {row['partner_title']}"
        for row in partners if row.get('status') == 'active' and row.get('available')
    ]
    prep_steps = [
        {'title': row['title'], 'blocks_kits': bool(row['blocks_kits'])}
        for row in source_evidence(db, project, project.owner_id)
    ]
    return {
        'id': str(uuid4()),
        'title': s['title'],
        'headline': headline.strip(),
        'category': s['category'],
        'locality': locality or 'Local community',
        'organization_name': org.name if org else s['members'][0]['name'],
        'published_at': datetime.now(timezone.utc).isoformat(),
        'outcome_decision': latest['decision'] if latest else 'partial',
        'review_id': latest['id'] if latest else None,
        'outcome_explanation': latest['explanation'] if (latest and latest.get('publish_explanation')) else '',
        'original_need': original_need,
        'offered_vs_received': offered_vs_received,
        'checked_outputs': {
            'verified_minutes': int(view['proof']['verified_minutes']),
            'attended_count': attended_count,
            'received_units': int(view['proof']['received_units']),
            'kits_completed': int(view['proof']['kits_completed']),
            'kits_target': int(kit['target']) if kit else 0,
            'deliveries_confirmed': int(view['proof']['deliveries_confirmed']),
        },
        'limiting_component': limiting,
        'remaining_need': remaining_need,
        'partner_comment': partner_comment.strip(),
        'partner_verified': partner_verified,
        'preparation_steps': prep_steps,
        'allow_rerun': allow_rerun,
        'evidence_hash': evidence_hash,
        'snapshot': snapshot,
    }


def install(app, current, persist, event, organizer, rate, readiness, *, hackathon_demo=False):
    @app.get('/v1/projects/{pid}/outcome')
    def get_outcome(pid: str, request: Request):
        with SessionLocal() as db:
            user = current(request, db, optional=True)
            project = db.get(Project, pid)
            if not project or is_internal_container(project.state) or not (public_opportunity(db, project) or user and db.get(Membership, (pid, user.id))):
                raise HTTPException(404, 'Community effort not found.')
            return review_view(db, project, user.id if user else None, readiness)

    @app.post('/v1/projects/{pid}/outcome')
    def review(pid: str, body: OutcomeReview, request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            project = db.get(Project, pid)
            if not project:
                raise HTTPException(404, 'Community effort not found.')
            organizer(project, user)
            if len(body.explanation.strip()) < 10:
                raise HTTPException(422, 'Describe the result in at least ten characters.')
            if project.state['demo'] or is_internal_container(project.state) or project.state.get('help_request'):
                raise HTTPException(409, 'Use outcome reviews on regular community goals and events.')
            rate(('outcome-review', user.id), 20)
            state = copy.deepcopy(project.state)
            reviews = state.setdefault('outcome_reviews', {'history': [], 'requests': {}})
            digest = hashlib.sha256(json.dumps(body.model_dump(exclude={'revision', 'request_key'}), sort_keys=True).encode()).hexdigest()
            key = user.id + ':' + body.request_key
            if key in reviews['requests']:
                if reviews['requests'][key] != digest:
                    raise HTTPException(409, 'Use a new request key for a different review.')
                return {'ok': True, 'revision': project.revision, 'replayed': True}
            if project.revision != body.revision:
                raise HTTPException(409, 'This effort changed. Refresh and review the latest evidence.')
            # Lenders acquire asset then borrowing-project locks. Use that order here
            # too, so a custody change cannot race a successful outcome review.
            lock_sources_and_parent(db,project,body.revision,equipment=True)
            if project.revision != body.revision:
                raise HTTPException(409, 'The evidence changed during review. Refresh before saving the outcome.')
            if len(reviews['history']) >= 100:
                raise HTTPException(409, 'This effort has reached its outcome review limit.')
            view, snapshot, evidence_hash = evidence_snapshot(db, project, readiness)
            if is_closed(state) and body.decision == 'partial':
                raise HTTPException(409, 'Reopen the effort explicitly before recording a partial outcome that continues accepting help.')
            if body.decision == 'met' and (not view['requirements'] or view['stale'] or any(r['status'] != 'complete' for r in view['requirements'])):
                raise HTTPException(409, 'Complete and verify every requirement, and reconfirm any stale listing, before marking the target met.')
            if body.decision == 'reopen' and not is_closed(state):
                raise HTTPException(409, 'This effort is already open.')
            at = datetime.now(timezone.utc).isoformat()
            entry = dict(id=str(uuid4()), decision=body.decision, explanation=body.explanation.strip(), publish_explanation=body.publish_explanation,
                at=at, reviewed_by=user.id, revision=project.revision, evidence_hash=evidence_hash, snapshot=snapshot)
            reviews['history'].append(entry)
            reviews['requests'][key] = digest
            for membership in db.scalars(select(Membership).where(Membership.project_id == pid, Membership.user_id != user.id)):
                db.add(InboxMessage(id=str(uuid4()), recipient_id=membership.user_id, sender_id=user.id, project_id=pid,
                    subject='Your host reviewed the community outcome', created_at=at,
                    body=f"{state['title']}: {body.decision.replace('_', ' ')}. View Mission Control for the result. Existing commitments and individual service records are unchanged."))
            event(state, user, 'recorded an outcome review: ' + body.decision)
            persist(db, project, state, body.revision)
            return {'ok': True, 'revision': project.revision, 'review_id': entry['id']}

    @app.get('/v1/projects/{pid}/result-card')
    def get_result_card(pid: str, request: Request):
        with SessionLocal() as db:
            user = current(request, db, optional=True)
            project = db.get(Project, pid)
            if not project or is_internal_container(project.state) or not (
                public_opportunity(db, project) or (user and db.get(Membership, (pid, user.id)))
            ):
                raise HTTPException(404, 'Community effort not found.')
            card = project.state.get('result_card')
            if not card:
                return {'published': False, 'card': None}
            return {'published': True, 'card': _card_view(db, project, card, readiness)}

    @app.get('/v1/result-cards')
    def list_result_cards(request: Request, locality: str = Query(default='', max_length=120), category: str = Query(default='', max_length=64)):
        with SessionLocal() as db:
            current(request, db, optional=True)
            items = []
            for project in db.scalars(select(Project).where(Project.state['result_card']['id'].as_string().is_not(None))).all():
                if not public_opportunity(db, project):
                    continue
                card = project.state.get('result_card')
                if not card:
                    continue
                if category and card.get('category') != category:
                    continue
                if locality and locality.casefold() not in card.get('locality', '').casefold():
                    continue
                items.append(_card_view(db, project, card, readiness))
            items.sort(key=lambda c: c.get('published_at', ''), reverse=True)
            return {'items': items}

    @app.get('/v1/impact-stories/{pid}')
    def public_impact_story(pid: str, response: Response):
        if hackathon_demo:
            raise HTTPException(404, 'Practice results stay in the sandbox.')
        with SessionLocal() as db:
            project = db.get(Project, pid)
            if not project or project.state.get('demo') or not public_opportunity(db, project):
                raise HTTPException(404, 'This impact story is unavailable.')
            card = project.state.get('result_card')
            history = (project.state.get('outcome_reviews') or {}).get('history', [])
            if not card or not history or history[-1]['decision'] not in {'met', 'partial'}:
                raise HTTPException(404, 'This impact story is unavailable.')
            view = _card_view(db, project, card, readiness)
            if view['needs_review'] or view['outcome_decision'] != history[-1]['decision']:
                raise HTTPException(404, 'This impact story is unavailable pending host review.')
            location = project.state.get('location') or {}
            response.headers['Cache-Control'] = 'no-store'
            return {
                'project_id': project.id,
                'title': view['title'],
                'headline': view['headline'],
                'locality': ', '.join(location[k] for k in ('city','region') if location.get(k)),
                'published_at': view['published_at'],
                'outcome_decision': view['outcome_decision'],
                'outcome_explanation': view['outcome_explanation'],
                'checked_outputs': view['checked_outputs'],
            }

    @app.post('/v1/projects/{pid}/result-card/unpublish')
    def unpublish_result_card(pid: str, body: ResultCardUnpublish, request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            project = db.get(Project, pid)
            if not project:
                raise HTTPException(404, 'Community effort not found.')
            organizer(project, user)
            if not project.state.get('result_card'):
                return {'published': False}
            if project.revision != body.revision:
                raise HTTPException(409, 'This effort changed. Refresh before removing the result card.')
            state = copy.deepcopy(project.state)
            state.pop('result_card')
            event(state, user, 'removed the public result card')
            persist(db, project, state, body.revision)
            return {'published': False}

    @app.post('/v1/projects/{pid}/result-card')
    def publish_result_card(pid: str, body: ResultCardPublish, request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            project = db.get(Project, pid)
            if not project:
                raise HTTPException(404, 'Community effort not found.')
            organizer(project, user)
            s = normalize(project.state)
            if s.get('demo') or is_internal_container(s) or s.get('help_request'):
                raise HTTPException(409, 'Result cards can be published for regular community events and goals.')
            if s.get('visibility') != 'public':
                raise HTTPException(409, 'List this community effort publicly before publishing a result card.')
            history = (s.get('outcome_reviews') or {}).get('history', [])
            if not history or history[-1].get('decision') not in {'met', 'partial'}:
                raise HTTPException(409, 'Record a Met or Partly achieved outcome review before publishing a result card.')
            rate(('result-card', user.id), 20)
            state = copy.deepcopy(s)
            reqs = state.setdefault('result_card_requests', {})
            digest = hashlib.sha256(
                json.dumps(body.model_dump(exclude={'revision', 'request_key'}), sort_keys=True).encode()
            ).hexdigest()
            key = user.id + ':' + body.request_key
            if key in reqs:
                if reqs[key] != digest:
                    raise HTTPException(409, 'Use a new request key for a different result card update.')
                if not state.get('result_card'):
                    raise HTTPException(409, 'This result card was unpublished. Create a new publication to share it again.')
                return {'ok': True, 'revision': project.revision, 'card': _card_view(db, project, state['result_card'], readiness), 'replayed': True}
            if project.revision != body.revision:
                raise HTTPException(409, 'This effort changed. Refresh before publishing the result card.')
            lock_sources_and_parent(db, project, body.revision, equipment=True)
            if project.revision != body.revision:
                raise HTTPException(409, 'Evidence changed during publication. Refresh and try again.')
            card = build_result_card_payload(db, project, readiness, body.headline, body.partner_comment, body.allow_rerun)
            state['result_card'] = card
            reqs[key] = digest
            event(state, user, 'published a host-reviewed public result card')
            persist(db, project, state, body.revision)
            return {'ok': True, 'revision': project.revision, 'card': _card_view(db, project, card, readiness), 'replayed': False}

    @app.post('/v1/projects/{pid}/run-again')
    def run_this_again(pid: str, body: RunAgainRequest, request: Request):
        from .community import CommunityCreate, initial_community_state, preferences
        with SessionLocal() as db:
            user = current(request, db)
            rate(('run-again', user.id), 20, 3600)
            if user.email.endswith('@example.invalid'):
                raise HTTPException(403, 'Create an account to plan a recurring effort from this result card.')
            source = db.get(Project, pid)
            if not source or is_internal_container(source.state) or source.state.get('help_request') or source.state.get('microtask'):
                raise HTTPException(404, 'Community effort not found.')
            card = source.state.get('result_card')
            is_owner = source.owner_id == user.id
            if not is_owner and not (public_opportunity(db, source) and card and card.get('allow_rerun', True)):
                raise HTTPException(404, 'Reusable result card not found.')
            s = normalize(source.state)
            role_id_map = {}
            cloned_roles = []
            for r in s['roles']:
                if str(r.get('id', '')).startswith('delivery-') or r.get('delivery'):
                    continue
                new_rid = str(uuid4())
                role_id_map[r['id']] = new_rid
                copied_role = clone_role_config(r, new_rid)
                if not is_owner:
                    copied_role.pop('intake_template_id', None)
                cloned_roles.append(copied_role)

            old_kit = s.get('kit_program')
            old_recipe = (old_kit.get('recipes') or [None])[-1] if (old_kit and isinstance(old_kit.get('recipes'), list)) else old_kit
            old_parts = {pt['supply_id']: int(pt['per_kit']) for pt in (old_recipe or {}).get('parts', [])}
            new_target = body.target_kits if (old_recipe and body.target_kits) else (old_recipe['target'] if old_recipe else None)
            supply_id_map = {}
            cloned_supplies = []
            cloned_policies = {}
            for sup in s['supplies']:
                new_sid = str(uuid4())
                supply_id_map[sup['id']] = new_sid
                qty = int(sup.get('quantity', 1))
                if new_target and sup['id'] in old_parts:
                    qty = max(1, min(1000, old_parts[sup['id']] * new_target))
                cloned_supplies.append({
                    'id': new_sid,
                    'title': sup['title'],
                    'description': sup.get('description', ''),
                    'kind': sup.get('kind', 'donate'),
                    'quantity': qty,
                    'unit': sup.get('unit', 'items'),
                    **({'item_category': sup['item_category']} if sup.get('item_category') else {}),
                })
                pol = policy_for(s, sup['id'])
                if pol:
                    cloned_policies[new_sid] = copy.deepcopy(pol)

            clean_loc = Location(**{
                k: v for k, v in (s.get('location') or {}).items()
                if k in {'venue', 'city', 'region', 'country', 'lat', 'lng'}
            })
            draft_title = (body.title.strip() if body.title else f"Run again: {s['title']}")[:100]
            draft_body = CommunityDetails(
                title=draft_title,
                goal=s['goal'],
                category=s['category'],
                starts_at=None,
                ends_at=None,
                timezone=s['timezone'],
                location=clean_loc,
                visibility='private',
                roles=cloned_roles,
                supplies=cloned_supplies,
            )
            draft_state = initial_community_state(
                CommunityCreate(**draft_body.model_dump(), demo=bool(s.get('demo'))),
                user,
                preferences(db, user.id),
            )
            if cloned_policies:
                draft_state['supply_policies'] = cloned_policies
            if old_recipe and new_target:
                new_parts = [
                    {'supply_id': supply_id_map[pt['supply_id']], 'per_kit': int(pt['per_kit'])}
                    for pt in old_recipe.get('parts', [])
                    if pt['supply_id'] in supply_id_map
                ]
                if new_parts:
                    draft_state['kit_program'] = {
                        'recipes': [{
                            'title': old_recipe.get('title', 'Kit build'),
                            'target': new_target,
                            'version': 1,
                            'packing_role_id': role_id_map.get(old_recipe.get('packing_role_id')),
                            'parts': new_parts,
                            'at': datetime.now(timezone.utc).isoformat(),
                        }],
                        'allocations': [],
                    }
            live_card = _card_view(db, source, card, readiness) if card else None
            draft_state['inspired_by'] = {
                'source_project_id': source.id,
                'source_title': s['title'],
                'limiting_component': (live_card or {}).get('limiting_component', ''),
                'verified_kits': (live_card or {}).get('checked_outputs', {}).get('kits_completed', 0),
                'verified_minutes': (live_card or {}).get('checked_outputs', {}).get('verified_minutes', 0),
                'partner_comment': (live_card or {}).get('partner_comment', ''),
                'preparation_steps': (live_card or {}).get('preparation_steps', []),
            }
            event(draft_state, user, f"created a private draft from {s['title']}")
            new_proj = Project(
                id=str(uuid4()),
                owner_id=user.id,
                join_code=uuid4().hex[:14],
                revision=0,
                state=draft_state,
            )
            db.add(new_proj)
            db.flush()
            db.add(Membership(project_id=new_proj.id, user_id=user.id))
            db.commit()
            return {'id': new_proj.id, 'title': draft_state['title'], 'visibility': 'private'}
