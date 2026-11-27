"""Read-only M3 explainable recovery view over canonical recruitment, exclusions, and disruptions."""
from datetime import datetime, timezone

from fastapi import HTTPException, Request
from sqlalchemy import select

from .campaign_status import is_closed
from .community_domain import Preferences, normalize
from .db import (
    Membership,
    Project,
    RoleInvitation,
    SessionLocal,
    User,
    UserProfile,
    public_opportunity,
)
from .inventory import supply_quantities
from .preparation import source_evidence
from .recruitment import contexts, pending_invitations, person_input, pool_diagnostics, vacancies
from .recruitment_engine import fit, role_signature
from .role_offers import invitation_deadlines
from . import shift_rescue
from .skill_evidence import requirements as mission_requirements, reviewed_skills, valid_evidence


def _honest_next_steps(role, diagnostics, rescue_view):
    steps = []
    if role.get('credential'):
        steps.append('This role requires a manual credential review — confirm a qualified applicant in People & roles or share your project join code.')
    if role['skills']:
        steps.append(
            f"No eligible opted-in volunteers currently match {', '.join(role['skills'])} here. "
            'Consider easing or splitting the skill requirement or inviting a trusted neighbor directly.'
        )
    if role['minutes'] > 90:
        steps.append('Consider splitting this longer role into shorter shifts for volunteers with smaller time budgets.')
    if diagnostics.get('filtered_schedule_conflict', 0) > 0:
        steps.append('At least one opted-in neighbor has an overlapping LocalHands commitment; adjusting the schedule window may unlock coverage.')
    if diagnostics.get('filtered_unavailable_or_capacity', 0) > 0:
        steps.append('Some nearby opted-in neighbors currently have paused availability or reached their effort budget.')
    if rescue_view and rescue_view.get('eligible') and not rescue_view.get('configured', {}).get('enabled'):
        steps.append('Enable Shift Rescue in the Hosting panel to reach short-notice standby volunteers if a confirmed place opens.')
    if not steps:
        steps.append('Share the public listing or invite a known neighbor directly with your private join code.')
    return steps


def _proposal_still_eligible(db, project, state, proposal, schedules):
    role = next((r for r in state['roles'] if r['id'] == proposal['role_id']), None)
    if not role or role_signature(state, role) != proposal.get('role_signature'):
        return False
    user = db.get(User, proposal['user_id'])
    profile_row = db.get(UserProfile, proposal['user_id'])
    if not user or not profile_row:
        return False
    profile = Preferences(**profile_row.preferences).model_dump()
    if not profile['matching_opt_in']:
        return False
    person = person_input(project, state, user, profile, schedules, role)
    if not person:
        return False
    if mission_requirements(state):
        ev = valid_evidence(db, [project.owner_id], [user.id])
        person['reviewed_skills'] = reviewed_skills(state, ev[(project.owner_id, user.id)])
    return fit(state, role, person) is not None


def _default_constraints(state, candidate):
    role = next((r for r in state['roles'] if r['id'] == candidate['role_id']), None)
    items = []
    if role and role['skills']:
        items.append(f"Required skills: {', '.join(sorted(role['skills']))}")
    else:
        items.append('No required skills (open role)')
    if candidate.get('locality'):
        items.append(f"Area checked ({candidate['locality']})")
    if role:
        items.append(f"{role['minutes']}m within remaining capacity")
    items.append('No recorded LocalHands event overlap')
    items.append('Not excluded by prior decline or withdrawal')
    return items


def build_recovery_view(db, project, user, instant=None):
    instant = instant or datetime.now(timezone.utc)
    state = normalize(project.state)
    invitations = pending_invitations(db, project, state=state, at=instant)
    deadlines = invitation_deadlines(state)
    declined_rows = db.scalars(select(RoleInvitation).where(
        RoleInvitation.project_id == project.id,
        RoleInvitation.status == 'declined',
    )).all()
    roles_with_vacancies = vacancies(state, invitations)
    role_map = {r['id']: r for r in state['roles']}
    vacancies_map = {r['id']: r['vacancies'] for r in roles_with_vacancies}

    # 1. Separated disruption categories (never treated as interchangeable solver variables)
    missing_volunteers = []
    for role in state['roles']:
        if role.get('delivery'):
            continue
        rid = role['id']
        confirmed = sum(s['role_id'] == rid and s['status'] in {'confirmed', 'attended'} for s in state['role_signups'])
        pending_count = sum(inv.role_id == rid for inv in invitations)
        open_places = vacancies_map.get(rid, 0)
        withdrawn_count = sum(s['role_id'] == rid and s['status'] == 'withdrawn' for s in state['role_signups'])
        declined_count = sum(inv.role_id == rid for inv in declined_rows)
        if open_places > 0 or withdrawn_count > 0 or declined_count > 0:
            missing_volunteers.append({
                'role_id': rid,
                'title': role['title'],
                'slots': role['slots'],
                'confirmed': confirmed,
                'pending_invites': pending_count,
                'open_places': open_places,
                'withdrawn_count': withdrawn_count,
                'declined_count': declined_count,
                'skills': role['skills'],
                'minutes': role['minutes'],
                'credential': role.get('credential', ''),
                'tab': 'roles',
            })

    missing_stock = []
    for sid, item in supply_quantities(state).items():
        disputed = 0
        for pledge in state['supply_pledges']:
            if pledge['supply_id'] == sid and pledge.get('asset_id'):
                asset = db.get(Project, pledge['asset_id'])
                loan = next(
                    (r for r in (asset.state.get('equipment_asset', {}).get('reservations', []) if asset else [])
                     if r['id'] == pledge.get('asset_reservation')),
                    None,
                )
                if loan and loan['status'] == 'disputed':
                    disputed += pledge['quantity']
        missing_receipts = max(0, item['quantity'] - item['received'])
        if missing_receipts > 0 or item['custody_exception'] or disputed:
            blocked_reason = (
                'Disputed equipment loan' if disputed
                else 'Delivery custody exception' if item['custody_exception']
                else f'{missing_receipts} {item["unit"]} still awaiting receipt'
            )
            missing_stock.append({
                'supply_id': sid,
                'title': item['title'],
                'kind': item['kind'],
                'unit': item['unit'],
                'requested': item['quantity'],
                'received': item['received'],
                'pledged': item['pledged'],
                'available_to_offer': item['available'],
                'missing_receipts': missing_receipts,
                'blocked_reason': blocked_reason,
                'tab': 'supplies',
            })

    prep_rows = source_evidence(db, project, user.id, instant)
    blocked_preparation = [
        {
            'id': row['id'],
            'title': row['title'],
            'source_project_id': row['source_project_id'],
            'blocks_kits': row['blocks_kits'],
            'available': row['available'],
            'detail': row['detail'],
            'tab': 'opportunity' if row['source_project_id'] else 'mission',
        }
        for row in prep_rows
        if not row['complete']
    ]

    missing_transport = [
        {
            'id': job['id'],
            'title': job['title'],
            'status': job['status'],
            'accepted_quantity': job.get('accepted_quantity', 0),
            'tab': 'supplies' if job['status'] in {'scheduled', 'in_transit', 'delivered', 'exception'} else 'roles',
        }
        for job in state.get('delivery_jobs', [])
        if job['status'] not in {'delivered', 'canceled', 'returned'}
    ]

    # 2. Preserved commitments, disruptions, and project-scoped names only
    project_user_ids = {inv.user_id for inv in [*invitations, *declined_rows]}
    project_user_ids |= {ex['user_id'] for ex in state.get('recruitment_exclusions', [])}
    project_users = {
        row.id: row.name
        for row in (db.scalars(select(User).where(User.id.in_(project_user_ids))) if project_user_ids else [])
    }

    preserved_commitments = [
        {
            'signup_id': s['id'],
            'user_id': s['user_id'],
            'name': s['name'],
            'role_id': s['role_id'],
            'role_title': role_map.get(s['role_id'], {}).get('title', 'Volunteer role'),
            'status': s['status'],
            'verified_minutes': s.get('verified_minutes'),
            'preserved': True,
        }
        for s in state['role_signups']
        if s['status'] in {'confirmed', 'attended'}
    ]

    disrupted_places = []
    for s in state['role_signups']:
        if s['status'] == 'withdrawn':
            disrupted_places.append({
                'kind': 'withdrawn',
                'user_id': s['user_id'],
                'name': s['name'],
                'role_id': s['role_id'],
                'role_title': role_map.get(s['role_id'], {}).get('title', 'Volunteer role'),
                'at': s.get('created_at', ''),
                'excluded_from_reinvite': True,
            })
    for inv in declined_rows:
        disrupted_places.append({
            'kind': 'declined_invitation',
            'user_id': inv.user_id,
            'name': project_users.get(inv.user_id, 'Invited volunteer'),
            'role_id': inv.role_id,
            'role_title': role_map.get(inv.role_id, {}).get('title', 'Volunteer role'),
            'at': inv.created_at,
            'excluded_from_reinvite': True,
        })
    disrupted_places.sort(key=lambda item: item['at'], reverse=True)

    active_rescue_ids = {
        hold['id'] for hold in state.get('role_invite_reservations', []) if hold.get('rescue_id')
    }
    pending_views = [
        {
            'id': inv.id,
            'name': project_users.get(inv.user_id, 'Volunteer'),
            'role_id': inv.role_id,
            'role_title': role_map.get(inv.role_id, {}).get('title', 'Volunteer role'),
            'expires_at': deadlines.get(inv.id),
            'rescue': inv.id in active_rescue_ids,
        }
        for inv in invitations
    ]

    # 3. Solver run, staleness & live drift detection
    run = state.get('recruitment')
    live_drift = False
    revision_mismatch = bool(run and run['revision'] != project.revision)
    if run and not revision_mismatch and run.get('proposals'):
        check_state = {**state, '_pending_invitations': [{'user_id': inv.user_id} for inv in invitations]}
        prop_ids = list({p['user_id'] for p in run['proposals']})
        prop_schedules = contexts(db, prop_ids)
        for prop in run['proposals']:
            if not _proposal_still_eligible(db, project, check_state, prop, prop_schedules):
                live_drift = True
                break
    is_stale = bool(run and (revision_mismatch or live_drift))
    if not run:
        stale_reason = ''
    elif revision_mismatch:
        stale_reason = f"Computed at revision v{run['revision']}; project is now v{project.revision}. Recalculate before sending invitations."
    elif live_drift:
        stale_reason = 'A proposed volunteer’s availability, skills, or schedule changed since this run. Recalculate before sending invitations.'
    else:
        stale_reason = ''

    proposals_raw = run.get('proposals', []) if run else []
    candidates_raw = (run.get('candidates') or proposals_raw) if run else []
    proposed_ids = {p['id'] for p in proposals_raw}

    proposals = [
        {
            **p,
            'proposed': True,
            'constraints_checked': p.get('constraints_checked') or _default_constraints(state, p),
        }
        for p in proposals_raw
    ]
    alternates = [
        {
            **c,
            'proposed': False,
            'constraints_checked': c.get('constraints_checked') or _default_constraints(state, c),
            'tradeoff_note': 'Eligible backup — CP-SAT prioritized the primary proposal to maximize total role coverage and fit; you may invite this volunteer instead.',
        }
        for c in candidates_raw
        if c['id'] not in proposed_ids
    ]

    # 4. Project-scoped exclusions matching current role signatures
    excluded_for_role = []
    seen_exclusions = set()
    current_sigs = {r['id']: role_signature(state, r) for r in state['roles']}
    for ex in state.get('recruitment_exclusions', []):
        rid = ex['role_id']
        if rid in current_sigs and ex['signature'] == current_sigs[rid]:
            key = (ex['user_id'], rid)
            if key not in seen_exclusions:
                seen_exclusions.add(key)
                excluded_for_role.append({
                    'user_id': ex['user_id'],
                    'name': project_users.get(ex['user_id'], 'Previous volunteer'),
                    'role_id': rid,
                    'role_title': role_map.get(rid, {}).get('title', 'Volunteer role'),
                    'reason': 'Declined a previous invitation for this role',
                })
    for s in state['role_signups']:
        if s['status'] == 'withdrawn':
            rid = s['role_id']
            role = role_map.get(rid)
            sig = s.get('role_signature') or (current_sigs.get(rid) if role else None)
            if rid in current_sigs and sig == current_sigs[rid]:
                key = (s['user_id'], rid)
                if key not in seen_exclusions:
                    seen_exclusions.add(key)
                    excluded_for_role.append({
                        'user_id': s['user_id'],
                        'name': s['name'],
                        'role_id': rid,
                        'role_title': role_map.get(rid, {}).get('title', 'Volunteer role'),
                        'reason': 'Withdrew from this role',
                    })

    # 5. Aggregate privacy-safe pool filter diagnostics & unfilled honest next steps
    live_diagnostics = pool_diagnostics(db, project, state, roles_with_vacancies, invitations)
    diagnostics = {
        **live_diagnostics,
        'privacy_note': 'Aggregate counts only. Opted-out, busy, or ineligible neighbors remain private.',
    }

    rescue_view = shift_rescue.owner_view(db, project, state, instant)
    open_places_count = sum(r['vacancies'] for r in roles_with_vacancies)
    valid_proposed_count = len(proposals) if (run and not is_stale) else 0

    unfilled = []
    for role in roles_with_vacancies:
        if not role['vacancies'] or role.get('delivery'):
            continue
        proposed_for_role = sum(1 for p in proposals if p['role_id'] == role['id']) if run else 0
        remaining = max(0, role['vacancies'] - proposed_for_role)
        if remaining > 0:
            saved_unfilled = next((u for u in (run.get('unfilled', []) if run else []) if u['role_id'] == role['id']), None)
            reason = (
                saved_unfilled['reason'] if saved_unfilled
                else 'Recalculate recovery matches to inspect the current volunteer pool.' if not run
                else 'No eligible opted-in volunteers in the searched pool currently satisfy all requirements.'
            )
            unfilled.append({
                'role_id': role['id'],
                'title': role['title'],
                'places': remaining,
                'reason': reason,
                'honest_next_steps': _honest_next_steps(role, diagnostics, rescue_view),
            })

    after_confirmed = len(preserved_commitments)
    withdrawn_total = sum(1 for s in state['role_signups'] if s['status'] == 'withdrawn')
    before_after = {
        'before_confirmed_count': after_confirmed + withdrawn_total,
        'after_confirmed_count': after_confirmed,
        'open_places_count': open_places_count,
        'if_proposals_accepted_count': after_confirmed + valid_proposed_count,
        'remaining_gaps_after_proposals': max(0, open_places_count - valid_proposed_count),
        'preserved_commitments': preserved_commitments,
        'disrupted_places': disrupted_places,
        'pending_invitations': pending_views,
        'conditional_note': (
            'Existing confirmed commitments stay unchanged. Projected coverage assumes each invited '
            'volunteer chooses to accept; proposals never create automatic commitments.'
        ),
    }

    solver_status = run['status'] if run else None
    solver_analysis = {
        'has_run': bool(run),
        'solver': 'OR-Tools CP-SAT',
        'status': solver_status,
        'optimality_proven': solver_status == 'OPTIMAL',
        'coverage_status': run.get('coverage_status') if run else None,
        'input_revision': run['revision'] if run else None,
        'current_revision': project.revision,
        'is_stale': is_stale,
        'live_drift': live_drift,
        'stale_reason': stale_reason,
        'trigger': run.get('trigger') if run else None,
        'created_at': run.get('created_at') if run else None,
        'seconds': run.get('seconds') if run else None,
        'open_places_targeted': open_places_count,
        'proposed_count': len(proposals),
        'remaining_unfilled_count': sum(u['places'] for u in unfilled),
        'candidate_count': run.get('candidate_count', 0) if run else 0,
        'pool_limit': run.get('pool_limit', 200) if run else 200,
        'shortlist_limit': run.get('shortlist_limit', 20) if run else 20,
        'pool_truncated': run.get('pool_truncated', False) if run else False,
        'scope': run.get('scope', 'Opted-in volunteers. Maximum effort per opportunity and recorded event overlaps are checked.') if run else '',
    }

    return {
        'id': project.id,
        'revision': project.revision,
        'closed': is_closed(state),
        'demo': bool(state['demo']),
        'disruptions': {
            'missing_volunteers': {
                'label': 'Volunteer staffing — matched through CP-SAT role recruitment or Shift Rescue.',
                'items': missing_volunteers,
            },
            'missing_stock': {
                'label': 'Physical goods & equipment — resolved through supply offers and host receipts, never volunteer matching.',
                'items': missing_stock,
            },
            'blocked_preparation': {
                'label': 'Linked preparation — resolved through each Skill Mission’s own review workflow.',
                'items': blocked_preparation,
            },
            'missing_transport': {
                'label': 'Donation transport — resolved through recipient approval, driver consent, and handoff counts.',
                'items': missing_transport,
            },
        },
        'before_after': before_after,
        'solver_analysis': solver_analysis,
        'proposals': proposals,
        'alternates': alternates,
        'excluded_for_role': excluded_for_role,
        'pool_diagnostics': diagnostics,
        'unfilled': unfilled,
        'shift_rescue': rescue_view,
    }


def install(app, current, organizer):
    @app.get('/v1/projects/{pid}/recovery')
    def recovery_report(pid: str, request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            project = db.get(Project, pid)
            if (
                not project
                or project.state.get('equipment_asset')
                or not (public_opportunity(db, project) or db.get(Membership, (pid, user.id)))
            ):
                raise HTTPException(404, 'Community opportunity not found.')
            organizer(project, user)
            return build_recovery_view(db, project, user)
