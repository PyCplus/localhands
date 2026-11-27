"""Recomputable readiness from existing commitments, stock, loans, handoffs and DAG."""
from datetime import datetime, timezone

from fastapi import HTTPException, Request
from sqlalchemy import select, func

from .community_domain import normalize, is_internal_container
from .db import Contribution, Membership, Project, ResourcePublication, SessionLocal, public_opportunity, resource_map_available
from .inventory import FRESHNESS, supply_quantities
from .kits import projection as kit_projection
from .recruitment import pending_invitations
from .preparation import source_evidence
from .partner_coordination import partner_evidence
from .campaign_status import is_closed
from .campaign_guide import campaign_brief


def readiness(db, project, user_id=None, instant=None):
    instant = instant or datetime.now(timezone.utc)
    state = normalize(project.state)
    host = project.owner_id == user_id
    requirements, actions = [], []

    def add(kind, identifier, title, needed, committed, fulfilled, pending, tab, detail, *, blocked=False, target=None):
        gap = max(0, needed - committed)
        complete = fulfilled >= needed
        status = 'complete' if complete and not blocked else 'blocked' if gap or blocked else 'covered'
        requirements.append(dict(id=kind + ':' + identifier, kind=kind, title=title, needed=needed,
            committed=committed, fulfilled=fulfilled, pending=pending, gap=gap, status=status, tab=tab,
            detail=detail, target=target or identifier))
        if status != 'complete':
            label = {'role': 'Find volunteers' if gap else 'Review attendance', 'goods': 'Review supplies', 'equipment': 'Review equipment loan',
                     'transport': 'Find a driver' if not committed else 'Review handoff', 'task': 'Open task graph', 'kits': 'Review kit assembly', 'preparation': 'Review preparation', 'partner': 'Review partner coordination'}[kind]
            actions.append(dict(id=kind + ':' + identifier, label=label if host else 'See how to help', title=title, tab=tab, target=target or identifier, priority=0 if status == 'blocked' else 1))

    invitations = pending_invitations(db, project)
    disputed_users = {c.user_id for c in db.scalars(select(Contribution).where(Contribution.project_id == project.id))
                       if state.get('service_tracking', {}).get('records', {}).get(c.source_key, {}).get('status') == 'disputed'}
    for role in state['roles']:
        # Delivery has its own canonical handoff requirement below.
        if role.get('delivery'):
            continue
        signups = [s for s in state['role_signups'] if s['role_id'] == role['id']]
        accepted = sum(s['status'] in {'confirmed', 'attended'} for s in signups)
        attended = sum(s['status'] == 'attended' and s['user_id'] not in disputed_users for s in signups)
        offered = sum(i.role_id == role['id'] for i in invitations)
        add('role', role['id'], role['title'], role['slots'], accepted, attended, offered, 'roles',
            f'{accepted} accepted · {offered} invitations awaiting a response · {attended} participation records verified')
    for sid, item in supply_quantities(state).items():
        received = item['received']
        accepted = received + item['approved'] + item['in_transit']
        disputed = 0
        # Returns preserve evidence of a completed loan. Disputes suspend it, and an
        # approved reservation that was never collected expires as readiness evidence.
        for pledge in state['supply_pledges']:
            if pledge['supply_id'] != sid or not pledge.get('asset_id'):
                continue
            asset = db.get(Project, pledge['asset_id'])
            loan = next((r for r in asset.state.get('equipment_asset', {}).get('reservations', []) if r['id'] == pledge.get('asset_reservation')), None) if asset else None
            if loan and (loan['status'] == 'disputed' or loan['status'] == 'approved' and datetime.fromisoformat(loan['ends_at']) <= instant):
                if loan['status'] == 'disputed':
                    received = max(0, received - pledge['quantity'])
                    disputed += pledge['quantity']
                accepted = max(0, accepted - pledge['quantity'])
        kind = 'equipment' if item['kind'] == 'lend' else 'goods'
        add(kind, sid, item['title'], item['quantity'], min(item['quantity'], accepted), min(item['quantity'], received),
            item['unreviewed_pledged'] + item['awaiting_review'], 'supplies',
            f"{received} {'borrowed with receipt evidence' if kind == 'equipment' else 'received'} · {item['pledged']} offered or reserved · {max(0, item['quantity'] - received)} without receipt evidence",
            blocked=bool(disputed or item['custody_exception']))
    for job in state.get('delivery_jobs', []):
        if job['status'] in {'canceled', 'returned'}:
            continue
        accepted = int(job['status'] in {'scheduled', 'in_transit', 'delivered'})
        fulfilled = int(job['status'] == 'delivered' and job.get('accepted_quantity', 0) > 0)
        add('transport', job['id'], 'Deliver ' + job['title'], 1, accepted, fulfilled, int(job['status'] == 'proposed'), 'supplies' if fulfilled or accepted else 'roles',
            f"{job['status'].replace('_', ' ')} · {job.get('accepted_quantity', 0)} units confirmed by the recipient", blocked=job['status'] == 'exception', target=job['pledge_id'] if accepted else job['role_id'])
    kit = kit_projection(state)
    preparation = source_evidence(db, project, user_id, instant)
    partners = partner_evidence(db, project, user_id, instant)
    partner_blocks = any(row['blocks_kits'] and (row['status'] != 'active' or not row['available'] or row['verified_count'] < row['needed_count']) for row in partners)
    preparation_blocks = any(row['blocks_kits'] and not row['complete'] for row in preparation) or partner_blocks
    if kit:
        add('kits', 'build', kit['title'], kit['target'], min(kit['target'], kit['assembled'] + kit['reserved'] + kit['materials_buildable']), kit['assembled'],
            kit['reserved'], 'host' if host else 'supplies',
            f"{kit['assembled']} complete kits verified · {kit['reserved']} builds reserved · {kit['materials_buildable']} buildable from received stock" + (' · Preparation must be verified before assembly' if preparation_blocks else ''), blocked=preparation_blocks)
    for row in preparation:
        add('preparation', row['id'].split(':',1)[1], row['title'], row['needed'], row['committed'], row['fulfilled'], 0,
            'opportunity' if row['source_project_id'] else 'mission', row['detail'], blocked=not row['available'], target=row['source_project_id'] or '')
    for row in partners:
        if row['status'] in {'active', 'revoked'}:
            is_complete = row['status'] == 'active' and row['available'] and row['verified_count'] >= row['needed_count']
            committed = row['verified_count'] if (row['status'] == 'active' and row['available']) else 0
            detail = (
                f"{row['partner_org_name']}: {row['verified_count']} of {row['needed_count']} partner deliverables verified (counted once on partner project)"
                if row['status'] == 'active' and row['available']
                else f"{row['partner_org_name']}: partner dependency {row['status']}"
            )
            add('partner', row['id'], row['partner_title'], row['needed_count'], committed, committed,
                0, 'host' if host else 'mission', detail, blocked=not is_complete and (not row['available'] or row['revoked']), target=row['id'])
    completed = {task['id'] for task in state['tasks'] if task.get('done')}
    for task in state['tasks'] if user_id and db.get(Membership, (project.id, user_id)) else []:
        assignment = next((a for a in state['assignments'] if a['task_id'] == task['id'] and a['status'] in {'accepted', 'completed'}), None)
        pending = sum(a['task_id'] == task['id'] and a['status'] == 'invited' for a in state['assignments'])
        dependencies = [t['title'] for t in state['tasks'] if t['id'] in task['deps'] and t['id'] not in completed]
        add('task', task['id'], task['title'], 1, int(bool(assignment) or task['id'] in completed), int(task['id'] in completed), pending, 'planner',
            ('Waiting for ' + ', '.join(dependencies)) if dependencies else 'Prerequisites complete' if task['deps'] else 'No prerequisites', blocked=bool(dependencies))
    publication = db.get(ResourcePublication, project.id) if resource_map_available(db) else None
    stale = bool(publication and (datetime.fromisoformat(publication.expires_at) <= instant or instant - datetime.fromisoformat(publication.confirmed_at) > FRESHNESS))
    deadline = state.get('ends_at') or (state.get('microtask') or {}).get('due_at')
    incomplete = any(row['status'] != 'complete' for row in requirements)
    overdue = bool(deadline and datetime.fromisoformat(deadline) < instant and incomplete)
    blocked = [row for row in requirements if row['status'] == 'blocked']
    count = len(requirements)
    coverage = round(100 * sum(min(1, row['committed'] / row['needed']) for row in requirements) / count) if count else 0
    evidence = round(100 * sum(min(1, row['fulfilled'] / row['needed']) for row in requirements) / count) if count else 0
    verified_minutes = db.scalar(select(func.coalesce(func.sum(Contribution.minutes), 0)).where(Contribution.project_id == project.id))
    guide = campaign_brief(
        db, project, state, requirements, preparation, kit, user_id, instant,
        stale=stale, overdue=overdue, invitations=invitations,
    )
    return dict(id=project.id, revision=project.revision, closed=is_closed(state),kits=kit, checked_at=instant.isoformat(),title=state['title'], goal=state['goal'], is_organizer=host,
        deadline=deadline, timezone=state['timezone'], status='needs_reconfirmation' if stale else 'overdue' if overdue else 'blocked' if blocked else 'complete' if count and not incomplete else 'covered' if count else 'not_configured',
        stale=stale, overdue=overdue, blocker_count=len(blocked), coverage_percent=coverage, evidence_percent=evidence,
        requirements=requirements, preparation=preparation, preparation_blocks_assembly=preparation_blocks, partner_dependencies=partners,
        actions=sorted(actions, key=lambda row: (0 if row['id'].startswith('preparation:') else 1,row['priority']))[:5],
        proof=dict(verified_minutes=verified_minutes, received_units=sum(item['received'] for item in supply_quantities(state).values() if item['kind'] == 'donate'),
            kits_completed=kit['assembled'] if kit else 0, deliveries_confirmed=sum(job['status'] == 'delivered' for job in state.get('delivery_jobs', [])),
            partner_verified_references=sum(row['verified_count'] for row in partners if row['status'] == 'active' and row['available'])),
        explanation='Coverage counts accepted people and approved or received resources. Verified progress counts completed work and actual receipts. Each requirement has equal weight; these are progress measures, not a prediction or a computed schedule.',
        **guide)


def install(app, current):
    @app.get('/v1/projects/{pid}/mission-control')
    def mission_control(pid: str, request: Request):
        with SessionLocal() as db:
            user = current(request, db, optional=True)
            project = db.get(Project, pid)
            if not project or is_internal_container(project.state) or not (public_opportunity(db, project) or user and db.get(Membership, (pid, user.id))):
                raise HTTPException(404, 'Community opportunity not found.')
            return readiness(db, project, user.id if user else None)
