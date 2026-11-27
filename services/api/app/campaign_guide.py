"""Read-only M2 campaign brief, location policy, and personalized ways to help."""
from sqlalchemy import select

from .campaign_status import is_closed
from .community_domain import (
    Preferences,
    has_published_area,
    opportunity_ended,
    opportunity_kind,
)
from .contribution_plans import contribution_plan
from .db import Project, ResourceOrganization, UserProfile, resource_map_available
from .delivery import role_window
from .domain import ACTIVE, role_minutes
from .inventory import ACTIVE_STATUSES, supply_quantities
from .recruitment import contexts
from .recruitment_engine import ACTIVE_SIGNUPS, fit, locality_fit, overlaps
from .role_offers import invitation_deadlines
from .skill_evidence import requirements as mission_requirements, reviewed_skills, valid_evidence


DISCLAIMER = (
    'Suggestions are read-only and never enroll you or create a commitment. '
    'Every request, invitation, or supply offer requires your explicit confirmation.'
)

_BLOCKER_PRIORITY = {
    'preparation': 1,
    'role': 2,
    'kits': 3,
    'goods': 4,
    'equipment': 5,
    'transport': 6,
    'task': 7,
}


def _public_location_policy(state):
    mission = state.get('microtask') or {}
    loc = state.get('location') or {}
    locality_parts = [loc.get(k, '').strip() for k in ('city', 'region', 'country') if loc.get(k, '').strip()]
    locality = ', '.join(locality_parts)
    if mission.get('work_mode') == 'remote':
        return {
            'mode': 'remote',
            'public_label': 'Remote Skill Mission',
            'privacy_note': 'Completed remotely — no in-person venue required.',
        }
    venue = loc.get('venue', '').strip()
    if venue:
        label = f'{venue} · {locality}' if locality else venue
        return {
            'mode': 'public_venue',
            'public_label': label,
            'privacy_note': 'Public venue listed by the organizer. Any extra arrival details arrive via Inbox after confirmation.',
        }
    return {
        'mode': 'approximate_area',
        'public_label': locality or 'Area shared by organizer',
        'privacy_note': 'Approximate area only. Exact meeting instructions stay private until the host confirms your place and messages your Inbox.',
    }


def _primary_blocker(requirements, preparation):
    blocked = [r for r in requirements if r['status'] == 'blocked']
    if not blocked:
        return None
    prep_blocking = {row['id'] for row in preparation if row.get('blocks_kits')}

    def sort_key(row):
        if row['id'] in prep_blocking:
            return (0, row['title'])
        return (_BLOCKER_PRIORITY.get(row['kind'], 8), row['title'])

    top = min(blocked, key=sort_key)
    return {
        'id': top['id'],
        'kind': top['kind'],
        'title': top['title'],
        'detail': top['detail'],
        'tab': top['tab'],
        'target': top['target'],
        'blocks_assembly': top['id'] in prep_blocking,
    }


def _viewer_status(db, project, state, user_id, invitations, profile):
    if not user_id:
        return None
    role_titles = {r['id']: r['title'] for r in state['roles']}
    supply_map = {s['id']: s for s in state['supplies']}
    signups = [
        {
            'id': row['id'],
            'role_id': row['role_id'],
            'role_title': role_titles.get(row['role_id'], 'Volunteer role'),
            'status': row['status'],
            'verified_minutes': row.get('verified_minutes'),
        }
        for row in state['role_signups']
        if row['user_id'] == user_id
    ]
    deadlines = invitation_deadlines(state)
    my_invites = [
        {
            'id': inv.id,
            'role_id': inv.role_id,
            'role_title': role_titles.get(inv.role_id, 'Volunteer role'),
            'expires_at': deadlines.get(inv.id),
        }
        for inv in invitations
        if inv.user_id == user_id
    ]
    pledges = [
        {
            'id': row['id'],
            'supply_id': row['supply_id'],
            'title': supply_map.get(row['supply_id'], {}).get('title', 'Supply'),
            'unit': supply_map.get(row['supply_id'], {}).get('unit', 'items'),
            'quantity': row['quantity'],
            'status': row['status'],
            'rejected_quantity': row.get('rejected_quantity', 0),
            'contribution_plan_id': row.get('contribution_plan_id'),
        }
        for row in state['supply_pledges']
        if row['user_id'] == user_id and row['status'] != 'canceled'
    ]
    return {
        'is_organizer': project.owner_id == user_id,
        'role_signups': signups,
        'pending_invitations': my_invites,
        'supply_pledges': pledges,
        'has_profile_skills': bool(profile['skills']),
        'has_profile_locality': has_published_area(profile),
        'matching_available': bool(profile['matching_available']),
        'matching_capacity_minutes': int(profile['matching_capacity_minutes']),
    }


def _host_ways_to_help(state, preparation, kit, requirements, primary_blocker):
    suggestions = []
    requested_count = sum(1 for s in state['role_signups'] if s['status'] == 'requested')
    if requested_count:
        suggestions.append({
            'id': 'host:confirm_roles',
            'kind': 'host',
            'title': f'Review {requested_count} pending volunteer ' + ('request' if requested_count == 1 else 'requests'),
            'helps': 'Move interested volunteers from requested to confirmed.',
            'why': 'Pending requests do not reserve active coverage until you confirm.',
            'eligibility': 'organizer',
            'availability_prompt': '',
            'cta': 'Confirm volunteers',
            'tab': 'host',
            'target': 'lh-host-people',
            'is_primary_blocker': bool(primary_blocker and primary_blocker['kind'] == 'role'),
        })
    has_withdrawn = any(s['status'] == 'withdrawn' for s in state['role_signups'])
    if state.get('recruitment') or has_withdrawn:
        suggestions.append({
            'id': 'host:recovery',
            'kind': 'recovery',
            'title': 'Review recovery replacements and preserved places',
            'helps': 'Cover released or open roles without disturbing existing commitments.',
            'why': 'Check solver status, excluded decliners, and send consent-based invitations.',
            'eligibility': 'organizer',
            'availability_prompt': '',
            'cta': 'Open recovery view',
            'tab': 'host',
            'target': 'lh-host-recovery',
            'is_primary_blocker': bool(primary_blocker and primary_blocker['kind'] == 'role'),
        })
    blocked_prep = [row for row in preparation if not row['complete']]
    if blocked_prep:
        first = blocked_prep[0]
        suggestions.append({
            'id': 'host:' + first['id'],
            'kind': 'preparation',
            'title': f"Check preparation: {first['title']}",
            'helps': 'Verify preparation deliverables so downstream work can proceed.',
            'why': first['detail'],
            'eligibility': 'organizer',
            'availability_prompt': '',
            'cta': 'Review preparation',
            'tab': 'opportunity' if first.get('source_project_id') else 'mission',
            'target': first.get('source_project_id') or '',
            'is_primary_blocker': bool(primary_blocker and primary_blocker['id'] == first['id']),
        })
    awaiting_supplies = sum(1 for p in state['supply_pledges'] if p['status'] in ACTIVE_STATUSES)
    if awaiting_supplies:
        suggestions.append({
            'id': 'host:supplies',
            'kind': 'goods',
            'title': f'Record receipts for {awaiting_supplies} active supply ' + ('offer' if awaiting_supplies == 1 else 'offers'),
            'helps': 'Only received stock counts toward verified progress and kit capacity.',
            'why': 'Confirm arrived quantities or review substitute offers.',
            'eligibility': 'organizer',
            'availability_prompt': '',
            'cta': 'Review supplies',
            'tab': 'host',
            'target': 'lh-host-supplies',
            'is_primary_blocker': bool(primary_blocker and primary_blocker['kind'] in {'goods', 'equipment'}),
        })
    prep_blocking = any(row.get('blocks_kits') and not row.get('complete') for row in preparation)
    if kit and kit['can_reserve'] > 0 and not prep_blocking:
        suggestions.append({
            'id': 'host:kits',
            'kind': 'kits',
            'title': f"Reserve and verify up to {kit['can_reserve']} complete kits",
            'helps': 'Turn received stock into checked kits for this campaign.',
            'why': f"{kit['assembled']} of {kit['target']} kits verified so far.",
            'eligibility': 'organizer',
            'availability_prompt': '',
            'cta': 'Manage kit assembly',
            'tab': 'host',
            'target': 'lh-kit-inventory',
            'is_primary_blocker': bool(primary_blocker and primary_blocker['kind'] == 'kits'),
        })
    if requirements and all(r['status'] == 'complete' for r in requirements):
        suggestions.append({
            'id': 'host:outcome',
            'kind': 'outcome',
            'title': 'Record the final community outcome',
            'helps': 'Every requirement has verified evidence.',
            'why': 'Save a permanent outcome review in Mission Control.',
            'eligibility': 'organizer',
            'availability_prompt': '',
            'cta': 'Record outcome',
            'tab': 'mission',
            'target': 'lh-outcome-panel',
            'is_primary_blocker': False,
        })
    return suggestions[:5]


def campaign_brief(db, project, state, requirements, preparation, kit, user_id, instant, *, stale=False, overdue=False, invitations=()):
    org = db.get(ResourceOrganization, project.owner_id) if resource_map_available(db) else None
    organization = {'name': org.name, 'kind': org.kind, 'verified': bool(org.verified_at)} if org else None
    location_policy = _public_location_policy(state)
    primary_blocker = _primary_blocker(requirements, preparation)
    readiness_summary = {
        'verified_count': sum(r['status'] == 'complete' for r in requirements),
        'accepted_count': sum(r['status'] == 'covered' for r in requirements),
        'missing_count': sum(r['status'] == 'blocked' for r in requirements),
        'total_count': len(requirements),
        'primary_blocker': primary_blocker,
    }
    deadline = state.get('ends_at') or (state.get('microtask') or {}).get('due_at')
    brief = {
        'organizer_name': state['members'][0]['name'],
        'organization': organization,
        'kind': opportunity_kind(state),
        'starts_at': state.get('starts_at'),
        'ends_at': state.get('ends_at'),
        'deadline': deadline,
        'timezone': state.get('timezone', 'America/New_York'),
        'location_policy': location_policy,
        'readiness_summary': readiness_summary,
    }

    profile_row = db.get(UserProfile, user_id) if user_id else None
    profile = Preferences(**(profile_row.preferences if profile_row else {})).model_dump()
    viewer_status = _viewer_status(db, project, state, user_id, invitations, profile)
    availability_conflicts = []
    closed = is_closed(state) or opportunity_ended(state, instant)

    if closed:
        return {
            'brief': brief,
            'viewer_status': viewer_status,
            'ways_to_help': [],
            'ways_to_help_note': 'This effort is closed to new applications and supply offers. Review verified progress and the host outcome below.',
            'ways_to_help_disclaimer': DISCLAIMER,
            'availability_conflicts': [],
        }

    if user_id and project.owner_id == user_id:
        return {
            'brief': brief,
            'viewer_status': viewer_status,
            'ways_to_help': _host_ways_to_help(state, preparation, kit, requirements, primary_blocker),
            'ways_to_help_note': 'Next organizer steps based on current registrations, stock, and verification state.',
            'ways_to_help_disclaimer': DISCLAIMER,
            'availability_conflicts': [],
        }

    suggestions = []
    primary_id = primary_blocker['id'] if primary_blocker else None
    supply_intake_open = not stale

    # 1. Incomplete preparation missions
    prep_ids = [row['source_project_id'] for row in preparation if row.get('available') and not row.get('complete') and row.get('committed', 0) < row.get('needed', 1) and row.get('source_project_id')]
    prep_projects = {p.id: p for p in db.scalars(select(Project).where(Project.id.in_(prep_ids)))} if prep_ids else {}
    schedules = contexts(db, [user_id]) if user_id else {}

    for row in preparation:
        sid = row.get('source_project_id')
        if not sid or not row.get('available') or row.get('complete') or row.get('committed', 0) >= row.get('needed', 1):
            continue
        src = prep_projects.get(sid)
        if not src:
            continue
        if user_id and (src.owner_id == user_id or any(s['user_id'] == user_id and s['status'] in ACTIVE_SIGNUPS for s in src.state.get('role_signups', []))):
            continue
        src_role = (src.state.get('roles') or [{}])[0]
        req_skills = src_role.get('skills', [])
        if user_id and req_skills and not (set(req_skills) <= set(profile['skills'])):
            continue
        skill_note = f"Matches your skills ({', '.join(req_skills)})" if req_skills else 'Beginner-friendly preparation mission'
        if not user_id:
            elig = 'sign_in_required'
            prompt = 'Sign in to check your skills and request this preparation mission.'
        elif not profile['matching_available']:
            elig = 'check_availability'
            prompt = 'Your profile availability is paused. Confirm you have time for this mission before applying.'
        else:
            elig = 'check_availability'
            prompt = 'Check the mission deadline and checklist before requesting.'
        suggestions.append({
            'id': 'prep:' + sid,
            'kind': 'preparation',
            'title': row['title'],
            'helps': ('Blocks kit assembly · ' if row.get('blocks_kits') else '') + row['detail'],
            'why': f"{skill_note}. {row['reason']}",
            'eligibility': elig,
            'availability_prompt': prompt,
            'cta': 'Open preparation mission',
            'tab': 'opportunity',
            'target': sid,
            'is_primary_blocker': primary_id == row['id'] or bool(row.get('blocks_kits')),
        })

    # 2. Open roles (non-delivery)
    has_active_role = bool(user_id and any(s['user_id'] == user_id and s['status'] in ACTIVE_SIGNUPS for s in state['role_signups']))
    has_pending_invite = bool(user_id and any(inv.user_id == user_id for inv in invitations))
    open_skilled_roles = False
    mission_mode = (state.get('microtask') or {}).get('work_mode')
    is_remote = mission_mode == 'remote'

    for role in state['roles']:
        if role.get('delivery'):
            continue
        occupied = sum(s['role_id'] == role['id'] and s['status'] in ACTIVE_SIGNUPS for s in state['role_signups']) + sum(inv.role_id == role['id'] for inv in invitations)
        open_slots = max(0, role['slots'] - occupied)
        if not open_slots:
            continue
        if role['skills']:
            open_skilled_roles = True
        if has_active_role or has_pending_invite:
            continue
        req_id = 'role:' + role['id']
        helps = f"{open_slots} " + ('place' if open_slots == 1 else 'places') + ' still open' + (' · Primary blocker' if primary_id == req_id else '')

        if not user_id:
            req_text = ', '.join(role['skills']) if role['skills'] else 'no required skills'
            suggestions.append({
                'id': req_id,
                'kind': 'role',
                'title': role['title'],
                'helps': helps,
                'why': f"Needs {req_text} · ~{role['minutes']} minutes.",
                'eligibility': 'sign_in_required',
                'availability_prompt': 'Sign in to check your skills, confirm your time, and request this role.',
                'cta': 'View role & sign in',
                'tab': 'roles',
                'target': role['id'],
                'is_primary_blocker': primary_id == req_id,
            })
            continue

        if not (set(role['skills']) <= set(profile['skills'])):
            continue

        win = role_window(state, role)
        if any(oid != project.id and overlaps(win, other) for oid, other in schedules.get(user_id, [])):
            availability_conflicts.append({
                'role_id': role['id'],
                'role_title': role['title'],
                'reason': 'Overlaps another recorded LocalHands commitment.',
            })
            continue

        area = (65, 'Remote Skill Mission') if is_remote else locality_fit(profile, state['location'])
        has_area = has_published_area(profile)
        if not is_remote and area is None and has_area:
            continue

        if not profile['matching_available']:
            elig = 'check_availability'
            prompt = 'Your profile availability is currently paused. Confirm you have time for this role before requesting.'
        elif profile['matching_capacity_minutes'] < role['minutes']:
            elig = 'check_availability'
            prompt = f"This role expects {role['minutes']} minutes, above your saved {profile['matching_capacity_minutes']}-minute budget. Confirm your time before requesting."
        elif not is_remote and area is None and not has_area:
            elig = 'check_availability'
            prompt = f"Add your city in Preferences or confirm you can reach {location_policy['public_label']}."
        elif state.get('starts_at'):
            elig = 'check_availability'
            prompt = 'Confirm you can make this date and time — LocalHands checks your other LocalHands commitments, not your personal calendar.'
        elif role.get('credential'):
            elig = 'check_credential'
            prompt = f"The host will review: {role['credential']}."
        else:
            elig = 'eligible'
            prompt = ''

        skill_reason = f"Matches your skills ({', '.join(role['skills'])})" if role['skills'] else 'Open to beginners (no required skills)'
        area_reason = area[1] if area else 'Location unconfirmed in your profile'
        suggestions.append({
            'id': req_id,
            'kind': 'role',
            'title': role['title'],
            'helps': helps,
            'why': f"{skill_reason} · {area_reason} · {role['minutes']}m expected.",
            'eligibility': elig,
            'availability_prompt': prompt,
            'cta': 'Review & request role',
            'tab': 'roles',
            'target': role['id'],
            'is_primary_blocker': primary_id == req_id,
        })

    # 3. Delivery roles (signed-in opted-in drivers only)
    if user_id and profile.get('delivery', {}).get('enabled') and not has_active_role and not has_pending_invite:
        member = next((m for m in state['members'] if m['id'] == user_id), None)
        task_load = sum(t['minutes'] for t in state['tasks'] if any(a['task_id'] == t['id'] and a['member_id'] == user_id and a['status'] in ACTIVE for a in state['assignments']))
        cap = min(profile['matching_capacity_minutes'], member['capacity']) if member else profile['matching_capacity_minutes']
        person_stub = {
            'id': user_id,
            'name': 'You',
            'profile': profile,
            'remaining': max(0, cap - task_load - role_minutes(state, user_id)),
            'conflict': False,
            'exclusions': set(),
        }
        ev = valid_evidence(db, [project.owner_id], [user_id]) if mission_requirements(state) else {}
        if ev:
            person_stub['reviewed_skills'] = reviewed_skills(state, ev[(project.owner_id, user_id)])
        for role in state['roles']:
            if not role.get('delivery'):
                continue
            occupied = sum(s['role_id'] == role['id'] and s['status'] in ACTIVE_SIGNUPS for s in state['role_signups']) + sum(inv.role_id == role['id'] for inv in invitations)
            if occupied >= role['slots']:
                continue
            win = role_window(state, role)
            if any(oid != project.id and overlaps(win, other) for oid, other in schedules.get(user_id, [])):
                availability_conflicts.append({
                    'role_id': role['id'],
                    'role_title': role['title'],
                    'reason': 'Overlaps another recorded LocalHands commitment.',
                })
                continue
            matched = fit(state, role, person_stub)
            if matched:
                suggestions.append({
                    'id': 'role:' + role['id'],
                    'kind': 'transport',
                    'title': role['title'],
                    'helps': 'Donation transport · Recipient approves custody and handoffs.',
                    'why': matched['reason'],
                    'eligibility': 'check_availability',
                    'availability_prompt': 'Confirm both pickup and drop-off windows before accepting a driver invitation.',
                    'cta': 'See delivery role',
                    'tab': 'roles',
                    'target': role['id'],
                    'is_primary_blocker': primary_id == 'role:' + role['id'],
                })

    # 4. Kit contribution plan (conditional shared-pool preview)
    covered_by_plan = set()
    if kit and kit['assembled'] < kit['target'] and supply_intake_open:
        floor = max(1, kit['assembled'] + kit['reserved'])
        desired = min(kit['target'], kit['assembled'] + kit['reserved'] + kit['materials_buildable'] + 3)
        if desired >= floor:
            plan = contribution_plan(state, desired)
            if not plan['quantities_available'] and plan['max_offerable_target'] >= floor:
                desired = plan['max_offerable_target']
                plan = contribution_plan(state, desired)
            if plan['quantities_available'] and plan['items']:
                covered_by_plan = {item['supply_id'] for item in plan['items']}
                names = ', '.join(f"{item['quantity']} {item['unit']} {item['title']}" for item in plan['items'][:3])
                suggestions.append({
                    'id': 'contribution_plan:' + str(desired),
                    'kind': 'contribution_plan',
                    'title': f'Offer a combined shopping list toward {desired} kits',
                    'helps': f"Combines missing components ({names}). Conditional on host-confirmed receipts and assembly.",
                    'why': 'Uses unreserved shared stock without guaranteeing completed kits or awarding credit before receipt.',
                    'eligibility': 'eligible' if user_id else 'sign_in_required',
                    'availability_prompt': '' if user_id else 'Sign in to review item checklists and offer supplies.',
                    'cta': 'Open contribution plan',
                    'tab': 'mission',
                    'target': 'lh-contribution-plan',
                    'is_primary_blocker': primary_id == 'kits:build',
                })

    # 5. Individual supply or equipment requests
    if supply_intake_open:
        quantities = supply_quantities(state)
        bottlenecks = set(kit['bottlenecks']) if kit else set()
        supply_rows = sorted(
            state['supplies'],
            key=lambda s: (0 if s['id'] in bottlenecks else 1, 0 if s['id'] not in covered_by_plan else 1, s['title']),
        )
        for sup in supply_rows:
            item = quantities[sup['id']]
            if item['available'] <= 0:
                continue
            req_id = ('equipment:' if sup['kind'] == 'lend' else 'goods:') + sup['id']
            verb = 'lend' if sup['kind'] == 'lend' else 'donate'
            suggestions.append({
                'id': req_id,
                'kind': 'equipment' if sup['kind'] == 'lend' else 'goods',
                'title': f"{sup['title']} ({item['available']} {sup['unit']} needed)",
                'helps': ('Kit bottleneck · ' if sup['id'] in bottlenecks else '') + f"{item['received']} received · {item['available']} still open to {verb}.",
                'why': f"Direct {verb} offer; points are recorded only after host receipt.",
                'eligibility': 'eligible' if user_id else 'sign_in_required',
                'availability_prompt': '' if user_id else 'Sign in to pledge items or review acceptance rules.',
                'cta': 'Lend this item' if sup['kind'] == 'lend' else 'Offer this supply',
                'tab': 'supplies',
                'target': sup['id'],
                'is_primary_blocker': primary_id == req_id or sup['id'] in bottlenecks,
            })

    if user_id and not profile['skills'] and open_skilled_roles and not any(s['kind'] == 'role' for s in suggestions):
        suggestions.append({
            'id': 'profile:skills',
            'kind': 'profile',
            'title': 'Add your skills to see matching roles',
            'helps': 'This effort has open skilled roles you may be able to help with.',
            'why': 'Your profile currently lists no skills.',
            'eligibility': 'check_availability',
            'availability_prompt': 'Add skills and optional availability in Preferences to unlock tailored role matches.',
            'cta': 'Update skills & availability',
            'tab': 'preferences',
            'target': 'skills',
            'is_primary_blocker': False,
        })

    suggestions.sort(key=lambda item: (0 if item['is_primary_blocker'] else 1))
    return {
        'brief': brief,
        'viewer_status': viewer_status,
        'ways_to_help': suggestions[:6],
        'ways_to_help_note': 'Matched against your saved skills, locality, and recorded LocalHands commitments.' if user_id else 'Sign in to match these opportunities against your skills and availability.',
        'ways_to_help_disclaimer': DISCLAIMER,
        'availability_conflicts': availability_conflicts,
    }
