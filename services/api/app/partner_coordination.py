"""M6: Partner-to-partner campaign coordination with reciprocal consent, deterministic locking, cycle rejection, and minimal projections."""
import copy
import hashlib
import json
from collections import deque
from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException, Request
from pydantic import Field
from sqlalchemy import select, update

from .campaign_status import is_closed
from .community_domain import CleanModel
from .db import (
    Contribution,
    InboxMessage,
    Membership,
    Project,
    ResourceOrganization,
    ResourcePublication,
    SessionLocal,
    User,
    mission_organization_approved,
    public_opportunity,
    resource_map_available,
)
from .inventory import FRESHNESS, supply_quantities

MAX_PARTNER_LINKS = 6


class PartnerAction(CleanModel):
    action: Literal['invite', 'accept', 'decline', 'revoke']
    partner_project_id: str | None = Field(default=None, max_length=64)
    parent_project_id: str | None = Field(default=None, max_length=64)
    link_id: str | None = Field(default=None, max_length=64)
    agreed_scope: str = Field(default='', max_length=300)
    agreed_quantity: int | None = Field(default=None, ge=1, le=10000)
    blocks_kits: bool = False
    reason: str = Field(default='', max_length=300)
    request_key: str = Field(min_length=8, max_length=100)


def _links(project: Project) -> list[dict]:
    return list((project.state or {}).get('partner_links', {}).get('links', []))


def _incoming(project: Project) -> list[dict]:
    return list((project.state or {}).get('partner_incoming', []))


def lock_projects_sorted(db, project_ids: set[str]):
    """Acquire locks on multiple projects strictly in ascending UUID order to avoid deadlocks."""
    ordered = sorted({pid for pid in project_ids if pid})
    for pid in ordered:
        db.execute(update(Project).where(Project.id == pid).values(revision=Project.revision))
    rows = {}
    for pid in ordered:
        row = db.get(Project, pid)
        if row:
            db.refresh(row)
            rows[pid] = row
    return rows


def _creates_cycle(db, parent_pid: str, partner_pid: str) -> bool:
    """BFS over outbound invited/active partner links; True if parent_pid is reachable from partner_pid."""
    if parent_pid == partner_pid:
        return True
    visited = set()
    queue = deque([partner_pid])
    while queue:
        cur = queue.popleft()
        if cur in visited:
            continue
        visited.add(cur)
        proj = db.get(Project, cur)
        if not proj:
            continue
        for link in _links(proj):
            if link.get('status') in {'invited', 'active'}:
                nxt = link.get('partner_project_id')
                if nxt == parent_pid:
                    return True
                if nxt and nxt not in visited:
                    queue.append(nxt)
    return False


def _partner_counts(db, partner: Project, link: dict):
    """Aggregate-only progress for a partner campaign or Skill Mission (no personal identities)."""
    s = partner.state or {}
    records = list(db.scalars(select(Contribution).where(Contribution.project_id == partner.id)))
    real_contribs = [c for c in records if c.minutes > 0 or c.points > 0 or c.attendance > 0]
    role_slots = sum(r.get('slots', 0) for r in s.get('roles', []))
    verified_roles = sum(
        1 for row in s.get('role_signups', [])
        if row.get('status') == 'attended'
        and any(c.user_id == row.get('user_id') for c in real_contribs)
    )
    supplies = supply_quantities(s) if s.get('supplies') else {}
    supply_qty = sum(item.get('quantity', 0) for item in supplies.values())
    supply_received = sum(item.get('received', 0) for item in supplies.values())
    needed = max(1, link.get('agreed_quantity') or (role_slots + supply_qty))
    if s.get('kits') and link.get('agreed_quantity'):
        verified = min(needed, int((s.get('kit_program') or {}).get('assembled', 0)) + sum(
            row.get('assembled', 0) for row in (s.get('kit_program') or {}).get('allocations', []) if row.get('status') == 'verified'
        ))
    else:
        verified = min(needed, verified_roles + supply_received)
    return needed, verified


def partner_evidence(db, project: Project, viewer_id: str | None = None, instant: datetime | None = None) -> list[dict]:
    """Minimum safe projection across verified organization partners; omits rosters, credentials, notes, and messages."""
    instant = instant or datetime.now(timezone.utc)
    links = _links(project)
    if not links:
        return []
    is_owner = project.owner_id == viewer_id
    partner_ids = sorted({row['partner_project_id'] for row in links})
    partners = {p.id: p for p in db.scalars(select(Project).where(Project.id.in_(partner_ids)))} if partner_ids else {}
    orgs = (
        {o.owner_id: o for o in db.scalars(select(ResourceOrganization).where(
            ResourceOrganization.owner_id.in_({row['partner_org_id'] for row in links})
        ))}
        if resource_map_available(db) else {}
    )
    pubs = (
        {p.project_id: p for p in db.scalars(select(ResourcePublication).where(ResourcePublication.project_id.in_(partner_ids)))}
        if resource_map_available(db) else {}
    )

    out = []
    for link in links:
        status = link.get('status', 'invited')
        is_partner_owner = viewer_id == link.get('partner_org_id')
        if not is_owner and not is_partner_owner and status not in {'active', 'revoked'}:
            continue
        partner = partners.get(link['partner_project_id'])
        org = orgs.get(link.get('partner_org_id'))
        pub = pubs.get(link['partner_project_id'])
        ps = partner.state if partner else {}

        sandbox_mode = bool((project.state or {}).get('demo') and ps.get('demo'))
        org_verified = bool(org and org.verified_at) or sandbox_mode
        published = bool(partner and (sandbox_mode or public_opportunity(db, partner)) and org_verified)
        pub_stale = bool(pub and (
            datetime.fromisoformat(pub.expires_at) <= instant
            or instant - datetime.fromisoformat(pub.confirmed_at) > FRESHNESS
        ))
        abandoned = (ps.get('outcome_reviews', {}).get('history') or [{}])[-1].get('decision') == 'abandoned'
        revoked = status == 'revoked'
        available = bool(status == 'active' and published and not pub_stale and not abandoned)

        needed, verified = _partner_counts(db, partner, link) if (partner and available) else (max(1, link.get('agreed_quantity') or 1), 0)
        can_see_title = is_owner or is_partner_owner or (published and not revoked and not abandoned)
        org_name = org.name if org else link.get('partner_org_name', 'Verified partner')
        confirmed_at = link.get('responded_at') or link.get('invited_at', '')
        ref_payload = {
            'partner_project_id': link['partner_project_id'],
            'status': status,
            'available': available,
            'verified_count': verified,
            'needed_count': needed,
            'confirmed_at': confirmed_at,
        }
        ref_hash = hashlib.sha256(json.dumps(ref_payload, sort_keys=True).encode()).hexdigest()
        item = {
            'id': link['id'],
            'parent_project_id': project.id,
            'partner_project_id': link['partner_project_id'] if can_see_title else None,
            'partner_org_name': org_name,
            'partner_title': ps.get('title', 'Partner campaign') if can_see_title else 'Partner contribution pending review',
            'agreed_scope': link.get('agreed_scope', ''),
            'agreed_quantity': link.get('agreed_quantity'),
            'status': status,
            'blocks_kits': bool(link.get('blocks_kits')),
            'verified_count': verified,
            'needed_count': needed,
            'available': available,
            'stale': pub_stale or (not available and status == 'active'),
            'revoked': revoked,
            'confirmed_at': confirmed_at,
            'reference_hash': ref_hash,
        }
        if is_owner or is_partner_owner:
            item['revoked_reason'] = link.get('revoked_reason', '')
            item['invited_at'] = link.get('invited_at', '')
        out.append(item)
    return out


def install(app, current):
    @app.get('/v1/projects/{pid}/partners')
    def list_partners(pid: str, request: Request):
        with SessionLocal() as db:
            user = current(request, db, optional=True)
            viewer_id = user.id if user else None
            project = db.get(Project, pid)
            if not project or project.state.get('equipment_asset'):
                raise HTTPException(404, 'Community effort not found.')
            is_member = bool(viewer_id and db.get(Membership, (pid, viewer_id)))
            is_partner_viewer = bool(viewer_id and any(row.get('partner_org_id') == viewer_id for row in _links(project)))
            if not (public_opportunity(db, project) or is_member or is_partner_viewer):
                raise HTTPException(404, 'Community effort not found.')

            dependencies = partner_evidence(db, project, viewer_id)
            incoming = _incoming(project) if project.owner_id == viewer_id else []
            eligible_targets = []
            if project.owner_id == viewer_id and not project.state.get('demo'):
                verified_orgs = {
                    o.owner_id: o for o in db.scalars(select(ResourceOrganization).where(ResourceOrganization.verified_at.is_not(None)))
                } if resource_map_available(db) else {}
                existing_ids = {row['partner_project_id'] for row in _links(project) if row.get('status') in {'invited', 'active'}}
                candidates = db.scalars(select(Project)).all()
                for cand in candidates:
                    cs = cand.state or {}
                    if (
                        cand.id == pid
                        or cand.owner_id == project.owner_id
                        or cand.owner_id not in verified_orgs
                        or cand.id in existing_ids
                        or cs.get('demo')
                        or cs.get('equipment_asset')
                        or cs.get('help_request')
                        or is_closed(cs)
                        or not public_opportunity(db, cand)
                    ):
                        continue
                    if not _creates_cycle(db, pid, cand.id):
                        eligible_targets.append({
                            'id': cand.id,
                            'title': cs.get('title', 'Campaign'),
                            'org_name': verified_orgs[cand.owner_id].name,
                            'kind': 'Skill Mission' if cs.get('microtask') else ('Event' if cs.get('starts_at') else 'Goal'),
                        })
                eligible_targets.sort(key=lambda x: (x['org_name'], x['title']))

            return {
                'project_id': project.id,
                'revision': project.revision,
                'is_organizer': project.owner_id == viewer_id,
                'dependencies': dependencies,
                'incoming_invitations': incoming,
                'eligible_targets': eligible_targets[:50],
            }

    @app.post('/v1/projects/{pid}/partners')
    def mutate_partners(pid: str, body: PartnerAction, request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            if user.email.endswith('@example.invalid'):
                base_proj = db.get(Project, pid)
                if not base_proj or not base_proj.state.get('demo'):
                    raise HTTPException(403, 'Use a full verified account for cross-organization partner links.')
            base = db.get(Project, pid)
            if not base or base.state.get('equipment_asset'):
                raise HTTPException(404, 'Community effort not found.')

            # Determine involved projects cleanly so lock acquisition always obeys ascending ID order.
            lock_ids = {pid}
            if body.action == 'invite':
                if not body.partner_project_id:
                    raise HTTPException(422, 'Select a verified partner campaign to invite.')
                lock_ids.add(body.partner_project_id)
            else:
                if body.parent_project_id:
                    lock_ids.add(body.parent_project_id)
                for row in _links(base):
                    if row.get('id') == body.link_id:
                        lock_ids.add(row['partner_project_id'])
                for row in _incoming(base):
                    if row.get('id') == body.link_id:
                        lock_ids.add(row['parent_project_id'])

            locked = lock_projects_sorted(db, lock_ids)
            target_base = locked.get(pid)
            if not target_base:
                raise HTTPException(404, 'Community effort not found.')

            if body.action == 'invite':
                if target_base.owner_id != user.id:
                    raise HTTPException(403, 'Only the campaign organizer can invite partner organizations.')
                if target_base.state.get('help_request'):
                    raise HTTPException(409, 'Partner dependencies are supported on community goals and events.')
                if is_closed(target_base.state):
                    raise HTTPException(409, 'Reopen this effort before adding partner dependencies.')
                partner_proj = locked.get(body.partner_project_id)
                if not partner_proj or partner_proj.state.get('equipment_asset') or partner_proj.state.get('help_request'):
                    raise HTTPException(404, 'Partner campaign not found.')
                if partner_proj.owner_id == target_base.owner_id:
                    raise HTTPException(409, 'Use Preparation links for campaigns owned by your own organization.')
                sandbox_pair = bool(target_base.state.get('demo') and partner_proj.state.get('demo'))
                if not sandbox_pair:
                    if not mission_organization_approved(db, target_base.owner_id, lock=True):
                        raise HTTPException(403, 'Complete organization verification before inviting partner organizations.')
                    if not mission_organization_approved(db, partner_proj.owner_id, lock=True):
                        raise HTTPException(409, 'The partner organization is not currently verified.')
                    if not public_opportunity(db, partner_proj):
                        raise HTTPException(409, 'Only public partner campaigns or Skill Missions can be linked.')
                if is_closed(partner_proj.state):
                    raise HTTPException(409, 'That partner campaign is already closed.')
                scope_text = body.agreed_scope.strip()
                if len(scope_text) < 10:
                    raise HTTPException(422, 'Describe the shared partner scope in at least ten characters.')

                parent_state = copy.deepcopy(target_base.state)
                partner_state = copy.deepcopy(partner_proj.state)
                pl_obj = parent_state.setdefault('partner_links', {'links': [], 'requests': {}})
                req_key = f'{user.id}:{body.request_key}'
                if req_key in pl_obj['requests']:
                    return {'ok': True, 'link_id': pl_obj['requests'][req_key], 'replayed': True}
                active_links = [r for r in pl_obj['links'] if r.get('status') in {'invited', 'active'}]
                if len(active_links) >= MAX_PARTNER_LINKS:
                    raise HTTPException(409, f'A campaign supports up to {MAX_PARTNER_LINKS} partner dependencies.')
                if any(r.get('partner_project_id') == partner_proj.id for r in active_links):
                    raise HTTPException(409, 'This partner campaign is already linked or invited.')
                if _creates_cycle(db, target_base.id, partner_proj.id):
                    raise HTTPException(409, 'This partner link would create a dependency cycle.')

                org_row = db.get(ResourceOrganization, partner_proj.owner_id) if resource_map_available(db) else None
                parent_org_row = db.get(ResourceOrganization, target_base.owner_id) if resource_map_available(db) else None
                now_iso = datetime.now(timezone.utc).isoformat()
                link_id = str(uuid4())
                record = {
                    'id': link_id,
                    'parent_project_id': target_base.id,
                    'parent_org_id': target_base.owner_id,
                    'partner_project_id': partner_proj.id,
                    'partner_org_id': partner_proj.owner_id,
                    'partner_org_name': org_row.name if org_row else 'Verified Partner Org',
                    'agreed_scope': scope_text,
                    'agreed_quantity': body.agreed_quantity,
                    'blocks_kits': bool(body.blocks_kits),
                    'status': 'invited',
                    'invited_at': now_iso,
                    'responded_at': None,
                    'revoked_at': None,
                    'revoked_by': None,
                    'revoked_reason': '',
                }
                pl_obj['links'].append(record)
                pl_obj['requests'][req_key] = link_id

                inc_list = partner_state.setdefault('partner_incoming', [])
                inc_list.append({
                    'id': link_id,
                    'parent_project_id': target_base.id,
                    'parent_title': parent_state.get('title', 'Campaign'),
                    'parent_org_name': parent_org_row.name if parent_org_row else 'Partner Org',
                    'partner_project_id': partner_proj.id,
                    'agreed_scope': scope_text,
                    'agreed_quantity': body.agreed_quantity,
                    'blocks_kits': bool(body.blocks_kits),
                    'status': 'invited',
                    'invited_at': now_iso,
                })
                db.add(InboxMessage(
                    id=str(uuid4()),
                    recipient_id=partner_proj.owner_id,
                    sender_id=user.id,
                    project_id=partner_proj.id,
                    subject='Partner coordination invitation',
                    body=f"{parent_org_row.name if parent_org_row else 'A verified organization'} invited {partner_state.get('title')} to coordinate: {scope_text}. Open Hosting panel → Partner coordination to review.",
                    created_at=now_iso,
                ))
                target_base.state = parent_state
                target_base.revision += 1
                partner_proj.state = partner_state
                partner_proj.revision += 1
                db.commit()
                return {'ok': True, 'link_id': link_id, 'status': 'invited'}

            # Locate existing link via parent project or incoming entry
            if not body.link_id:
                raise HTTPException(422, 'Specify a partner link ID.')
            parent_proj = locked.get(body.parent_project_id) if body.parent_project_id else target_base
            link_row = next((r for r in _links(parent_proj) if r.get('id') == body.link_id), None) if parent_proj else None
            if not link_row:
                inc_match = next((r for r in _incoming(target_base) if r.get('id') == body.link_id), None)
                if inc_match:
                    extra = lock_projects_sorted(db, lock_ids | {inc_match['parent_project_id']})
                    parent_proj = extra.get(inc_match['parent_project_id'])
                    link_row = next((r for r in _links(parent_proj) if r.get('id') == body.link_id), None) if parent_proj else None
            if not parent_proj or not link_row:
                raise HTTPException(404, 'Partner link not found.')

            partner_proj = locked.get(link_row['partner_project_id']) or db.get(Project, link_row['partner_project_id'])
            if not partner_proj:
                raise HTTPException(404, 'Partner campaign not found.')
            # Re-lock in strict sorted order if needed
            locked = lock_projects_sorted(db, {parent_proj.id, partner_proj.id})
            parent_proj = locked[parent_proj.id]
            partner_proj = locked[partner_proj.id]
            parent_state = copy.deepcopy(parent_proj.state)
            partner_state = copy.deepcopy(partner_proj.state)
            pl_obj = parent_state.setdefault('partner_links', {'links': [], 'requests': {}})
            target_link = next(r for r in pl_obj['links'] if r['id'] == body.link_id)
            req_key = f'{user.id}:{body.action}:{body.request_key}'
            if req_key in pl_obj['requests']:
                return {'ok': True, 'link_id': target_link['id'], 'status': target_link['status'], 'replayed': True}

            now_iso = datetime.now(timezone.utc).isoformat()
            if body.action in {'accept', 'decline'}:
                if user.id != partner_proj.owner_id:
                    raise HTTPException(403, 'Only the invited partner organization host can accept or decline this partnership.')
                if target_link['status'] != 'invited':
                    raise HTTPException(409, 'This partner invitation has already been resolved.')
                if body.action == 'accept':
                    sandbox_pair = bool(parent_state.get('demo') and partner_state.get('demo'))
                    if not sandbox_pair and (not mission_organization_approved(db, partner_proj.owner_id, lock=True) or not mission_organization_approved(db, parent_proj.owner_id, lock=True)):
                        raise HTTPException(409, 'Both organizations must hold active verification to coordinate.')
                    if _creates_cycle(db, parent_proj.id, partner_proj.id):
                        raise HTTPException(409, 'Accepting would create a dependency cycle.')
                    target_link['status'] = 'active'
                else:
                    target_link['status'] = 'declined'
                target_link['responded_at'] = now_iso
                for inc in partner_state.get('partner_incoming', []):
                    if inc.get('id') == target_link['id']:
                        inc['status'] = target_link['status']
                        inc['responded_at'] = now_iso
                db.add(InboxMessage(
                    id=str(uuid4()),
                    recipient_id=parent_proj.owner_id,
                    sender_id=user.id,
                    project_id=parent_proj.id,
                    subject=f"Partner coordination {target_link['status']}",
                    body=f"{partner_state.get('title')} {target_link['status']} your partner coordination link.",
                    created_at=now_iso,
                ))
            elif body.action == 'revoke':
                if user.id not in {parent_proj.owner_id, partner_proj.owner_id}:
                    raise HTTPException(403, 'Only the coordinating partner organizers can end this link.')
                if target_link['status'] not in {'invited', 'active'}:
                    raise HTTPException(409, 'This partner link is already closed.')
                reason_text = body.reason.strip()
                if len(reason_text) < 5:
                    raise HTTPException(422, 'Provide a brief reason (5+ characters) when ending a partner link.')
                target_link['status'] = 'revoked'
                target_link['revoked_at'] = now_iso
                target_link['revoked_by'] = user.id
                target_link['revoked_reason'] = reason_text
                for inc in partner_state.get('partner_incoming', []):
                    if inc.get('id') == target_link['id']:
                        inc['status'] = 'revoked'
                        inc['revoked_at'] = now_iso
                        inc['revoked_reason'] = reason_text
                other_host = partner_proj.owner_id if user.id == parent_proj.owner_id else parent_proj.owner_id
                other_pid = partner_proj.id if user.id == parent_proj.owner_id else parent_proj.id
                db.add(InboxMessage(
                    id=str(uuid4()),
                    recipient_id=other_host,
                    sender_id=user.id,
                    project_id=other_pid,
                    subject='Partner coordination ended',
                    body=f"Partner link for {parent_state.get('title')} was ended ({reason_text}). Existing volunteer commitments stay intact.",
                    created_at=now_iso,
                ))

            pl_obj['requests'][req_key] = target_link['status']
            parent_proj.state = parent_state
            parent_proj.revision += 1
            partner_proj.state = partner_state
            partner_proj.revision += 1
            db.commit()
            return {'ok': True, 'link_id': target_link['id'], 'status': target_link['status']}

    return mutate_partners
