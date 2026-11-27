"""Database-backed candidate retrieval and consent-based role recruitment."""
from collections import defaultdict
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import and_, delete, func, or_, select

from .community_domain import Preferences, normalize
from .db import InboxMessage, Membership, Project, RoleInvitation, User, UserProfile, VolunteerSearch, VolunteerSkill
from .domain import ACTIVE, role_minutes
from .delivery import job_for_role, role_window
from .role_offers import expired, invitation_deadlines
from .skill_evidence import requirements, reviewed_skills, valid_evidence
from .recruitment_engine import (
    ACTIVE_SIGNUPS, POOL_LIMIT, SHORTLIST_LIMIT, allocate, ended, fit, locality_fit, overlaps, role_signature, shortlist,
)


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def save_search_profile(db, user, profile):
    db.execute(delete(VolunteerSkill).where(VolunteerSkill.user_id == user.id))
    row = db.get(VolunteerSearch, user.id)
    if not profile.matching_opt_in or user.email.endswith('@example.invalid'):
        if row:
            db.delete(row)
        return
    if not row:
        row = VolunteerSearch(user_id=user.id)
        db.add(row)
    row.available = profile.matching_available
    row.capacity = profile.matching_capacity_minutes
    row.city = profile.city.strip().casefold()
    row.region = profile.region.strip().casefold()
    row.country = profile.country.strip().casefold()
    row.lat, row.lng, row.radius_km = profile.lat, profile.lng, profile.radius_km
    db.flush()
    for skill in set(profile.skills):
        db.add(VolunteerSkill(user_id=user.id, skill=skill))


def pending_invitations(db, project, *, state=None, at=None):
    at = at or datetime.now(timezone.utc)
    deadlines = invitation_deadlines(project.state if state is None else state)
    return [row for row in db.scalars(select(RoleInvitation).where(
        RoleInvitation.project_id == project.id, RoleInvitation.status == 'invited',
    )) if not expired(deadlines.get(row.id), at)]


def expire_invitations(db, project, state, at):
    ids={iid for iid,deadline in invitation_deadlines(state).items() if expired(deadline,at)}
    if not ids:
        return
    for row in db.scalars(select(RoleInvitation).where(RoleInvitation.id.in_(ids),
                          RoleInvitation.project_id==project.id,RoleInvitation.status=='invited')):
        row.status='expired'
    db.flush()  # Release the active-invitation unique index in this same transaction.
    state['role_invite_reservations']=[hold for hold in state['role_invite_reservations'] if hold['id'] not in ids]


def vacancies(state, invitations):
    roles = []
    for role in state['roles']:
        reserved = sum(signup['role_id'] == role['id'] and signup['status'] in ACTIVE_SIGNUPS
                       for signup in state['role_signups'])
        reserved += sum(invitation.role_id == role['id'] for invitation in invitations)
        roles.append({**role, 'vacancies': max(0, role['slots'] - reserved)})
    return roles


def contexts(db, user_ids):
    """Load schedules in two bulk queries, shared across every role in a run."""
    schedules = defaultdict(list)
    if not user_ids:
        return schedules
    member_projects = db.execute(select(Membership.user_id, Project).join(
        Project, Project.id == Membership.project_id,
    ).where(Membership.user_id.in_(user_ids))).all()
    for user_id, project in member_projects:
        state = normalize(project.state)
        active_task = any(item['member_id'] == user_id and item['status'] in ACTIVE
                          for item in state['assignments'])
        if active_task:
            schedules[user_id].append((project.id, state))
        roles={role['id']:role for role in state['roles']}
        for item in state['role_signups']:
            if item['user_id']==user_id and item['status'] in ACTIVE_SIGNUPS:
                schedules[user_id].append((project.id,role_window(state,roles.get(item['role_id']))))
    invited_projects = db.execute(select(RoleInvitation, Project).join(
        Project, Project.id == RoleInvitation.project_id,
    ).where(RoleInvitation.user_id.in_(user_ids), RoleInvitation.status == 'invited')).all()
    now=datetime.now(timezone.utc)
    for invitation, project in invited_projects:
        if not expired(invitation_deadlines(project.state).get(invitation.id),now):
            state=normalize(project.state)
            role=next((item for item in state['roles'] if item['id']==invitation.role_id),None)
            schedules[invitation.user_id].append((project.id,role_window(state,role)))
    return schedules


def person_input(project, state, user, profile, schedules, role=None):
    if project.owner_id == user.id or user.email.endswith('@example.invalid'):
        return None
    trip=job_for_role(state,role['id']) if role and role.get('delivery') else None
    if trip and trip['donor_id']==user.id:
        return None
    if any(item['user_id'] == user.id and item['status'] in ACTIVE_SIGNUPS
           for item in state['role_signups']):
        return None
    if any(item['user_id'] == user.id for item in state.get('_pending_invitations', [])):
        return None
    member = next((item for item in state['members'] if item['id'] == user.id), None)
    if not member and len(state['members']) >= 20:
        return None
    capacity = profile['matching_capacity_minutes']
    if member:
        if not member['available'] or not member['opted_in']:
            return None
        capacity = min(capacity, member['capacity'])
    task_load = sum(task['minutes'] for task in state['tasks']
                    if any(assignment['task_id'] == task['id'] and assignment['member_id'] == user.id
                           and assignment['status'] in ACTIVE for assignment in state['assignments']))
    exclusions = {(item['role_id'], item['signature']) for item in state.get('recruitment_exclusions', [])
                  if item['user_id'] == user.id}
    for signup in state['role_signups']:
        if signup['user_id'] == user.id and signup['status'] == 'withdrawn':
            role = next((item for item in state['roles'] if item['id'] == signup['role_id']), None)
            if role:
                exclusions.add((role['id'], signup.get('role_signature', role_signature(state, role))))
    return {
        'id': user.id, 'name': user.name, 'profile': profile,
        'remaining': max(0, capacity - task_load - role_minutes(state, user.id)),
        'conflict': any(other_id != project.id and overlaps(role_window(state,role), other)
                        for other_id, other in schedules[user.id]),
        'exclusions': exclusions,
    }


def candidate_rows(db, project, state, role, *, standby=False):
    query = select(User, UserProfile).join(UserProfile, UserProfile.user_id == User.id).join(
        VolunteerSearch, VolunteerSearch.user_id == User.id,
    ).where(VolunteerSearch.available.is_(True), VolunteerSearch.capacity >= role['minutes'])
    if standby:
        query=query.where(UserProfile.preferences['short_notice']['enabled'].as_boolean().is_(True))
    if role.get('delivery'):
        query=query.where(UserProfile.preferences['delivery']['enabled'].as_boolean().is_(True))
    required = sorted(set(role['skills']))
    if required:
        qualified = select(VolunteerSkill.user_id).where(VolunteerSkill.skill.in_(required)).group_by(
            VolunteerSkill.user_id,
        ).having(func.count() == len(required))
        query = query.where(User.id.in_(qualified))
    location = state['location']
    city_match = VolunteerSearch.city == location.get('city', '').strip().casefold()
    if (state.get('microtask') or {}).get('work_mode')=='remote':
        query = query.where(UserProfile.preferences['matching_remote'].as_boolean().is_(True))
    elif location.get('lat') is not None:
        # A conservative latitude bound. Exact distance and each user's radius follow.
        coordinate_match = and_(
            VolunteerSearch.lat.is_not(None),
            VolunteerSearch.lat.between(location['lat'] - 9.1, location['lat'] + 9.1),
        )
        query = query.where(or_(coordinate_match, and_(VolunteerSearch.lat.is_(None), city_match)))
    else:
        query = query.where(city_match)
    if state['visibility'] != 'public':
        query = query.where(User.id.in_(select(Membership.user_id).where(Membership.project_id == project.id)))
    return db.execute(query.order_by(User.id).limit(POOL_LIMIT + 1)).all()


def recruitment_input(db, project, state, *, role_id=None, refine=None):
    invitations = pending_invitations(db, project, state=state)
    roles = vacancies(state, invitations)
    state = {**state, '_pending_invitations': [{'user_id': item.user_id} for item in invitations]}
    pools, people = {}, {}
    truncated = False
    if not state['demo'] and not ended(state):
        for role in roles:
            if not role['vacancies'] or (role_id is not None and role['id']!=role_id):
                continue
            rows = candidate_rows(db, project, state, role, standby=refine is not None)
            truncated |= len(rows) > POOL_LIMIT
            pools[role['id']] = rows[:POOL_LIMIT]
            people.update({user.id: (user, profile) for user, profile in rows[:POOL_LIMIT]})
    schedules = contexts(db, list(people))
    evidence=valid_evidence(db,[project.owner_id],list(people)) if requirements(state) else {}
    edges = []
    evaluate=refine(list(people)) if refine else None
    for role in roles:
        matches = []
        for user, profile_row in pools.get(role['id'], []):
            profile = Preferences(**profile_row.preferences).model_dump()
            if not profile['matching_opt_in']:
                continue
            person = person_input(project, state, user, profile, schedules, role)
            if person and evidence:
                person['reviewed_skills']=reviewed_skills(state,evidence[(project.owner_id,user.id)])
            match = fit(state, role, person) if person else None
            if match and evaluate:
                match=evaluate(match,profile)
            if match:
                match['new_member'] = not any(member['id'] == user.id for member in state['members'])
                matches.append(match)
        edges.extend(shortlist(matches))
    members = {member['id'] for member in state['members']}
    pending_new_members = {invitation.user_id for invitation in invitations if invitation.user_id not in members}
    new_member_capacity=max(0, 20 - len(members) - len(pending_new_members))
    if not new_member_capacity:
        edges=[edge for edge in edges if not edge['new_member']]
    return roles,edges,new_member_capacity,len(people),truncated


def pool_diagnostics(db, project, state, roles, invitations, schedules=None):
    """Privacy-safe aggregate filter counts over opted-in volunteers (no PII or coordinates)."""
    zero = {
        'opted_in_checked': 0,
        'filtered_already_committed': 0,
        'filtered_declined_or_withdrawn': 0,
        'filtered_schedule_conflict': 0,
        'filtered_unavailable_or_capacity': 0,
        'filtered_skill_or_area': 0,
        'filtered_contact_or_quiet_limit': 0,
    }
    if state.get('demo') or ended(state):
        return zero
    open_roles = [r for r in roles if r['vacancies'] > 0 and not r.get('credential')]
    if not open_roles:
        return zero
    query = (
        select(User, UserProfile)
        .join(UserProfile, UserProfile.user_id == User.id)
        .join(VolunteerSearch, VolunteerSearch.user_id == User.id)
        .where(User.id != project.owner_id, User.email.not_like('%@example.invalid'))
    )
    if state['visibility'] != 'public':
        query = query.where(User.id.in_(select(Membership.user_id).where(Membership.project_id == project.id)))
    pool_rows = db.execute(query.order_by(User.id).limit(POOL_LIMIT)).all()
    if not pool_rows:
        return zero
    user_ids = [user.id for user, _ in pool_rows]
    if schedules is None:
        schedules = contexts(db, user_ids)
    req_reviews = set(requirements(state))
    evidence = valid_evidence(db, [project.owner_id], user_ids) if req_reviews else {}
    pending_ids = {item.user_id for item in invitations}
    active_signup_ids = {s['user_id'] for s in state['role_signups'] if s['status'] in ACTIVE_SIGNUPS}
    members_by_id = {m['id']: m for m in state['members']}
    is_remote = (state.get('microtask') or {}).get('work_mode') == 'remote'

    counts = dict(zero)
    for user, profile_row in pool_rows:
        profile = Preferences(**profile_row.preferences).model_dump()
        if not profile['matching_opt_in']:
            continue
        counts['opted_in_checked'] += 1
        if user.id in active_signup_ids or user.id in pending_ids:
            counts['filtered_already_committed'] += 1
            continue
        member = members_by_id.get(user.id)
        if not member and len(members_by_id) >= 20:
            counts['filtered_unavailable_or_capacity'] += 1
            continue

        # Classify why a non-committed volunteer did not match at least one open role.
        exclusions = {(item['role_id'], item['signature']) for item in state.get('recruitment_exclusions', []) if item['user_id'] == user.id}
        for s in state['role_signups']:
            if s['user_id'] == user.id and s['status'] == 'withdrawn':
                r_obj = next((r for r in state['roles'] if r['id'] == s['role_id']), None)
                if r_obj:
                    exclusions.add((r_obj['id'], s.get('role_signature', role_signature(state, r_obj))))

        task_load = sum(t['minutes'] for t in state['tasks']
                        if any(a['task_id'] == t['id'] and a['member_id'] == user.id and a['status'] in ACTIVE for a in state['assignments']))
        base_cap = min(profile['matching_capacity_minutes'], member['capacity']) if member else profile['matching_capacity_minutes']
        remaining = max(0, base_cap - task_load - role_minutes(state, user.id))
        avail_ok = profile['matching_available'] and (not member or (member['available'] and member['opted_in']))
        rev_skills = reviewed_skills(state, evidence.get((project.owner_id, user.id), [])) if req_reviews else set()

        matched_any = False
        reasons = set()
        for role in open_roles:
            trip_job = job_for_role(state, role['id']) if role.get('delivery') else None
            trip_role = role.get('delivery')
            if trip_job and trip_job['donor_id'] == user.id:
                reasons.add('skill_or_area')
                continue
            if trip_role:
                vehicle = profile.get('delivery', {})
                if (not vehicle.get('enabled') or any(vehicle[k] < trip_role[k] for k in ('kilograms', 'liters', 'lift_kilograms'))
                        or not locality_fit(profile, trip_role['pickup_area'])):
                    reasons.add('skill_or_area')
                    continue
            if not set(role['skills']) <= set(profile['skills']) or not req_reviews <= rev_skills:
                reasons.add('skill_or_area')
                continue
            area = (65, 'Remote') if is_remote and profile.get('matching_remote') else (None if is_remote else locality_fit(profile, state['location']))
            if area is None:
                reasons.add('skill_or_area')
                continue
            if not avail_ok or remaining < role['minutes']:
                reasons.add('unavailable_or_capacity')
                continue
            if any(other_id != project.id and overlaps(role_window(state, role), other) for other_id, other in schedules.get(user.id, [])):
                reasons.add('schedule_conflict')
                continue
            if (role['id'], role_signature(state, role)) in exclusions:
                reasons.add('declined_or_withdrawn')
                continue
            matched_any = True
            break

        if not matched_any:
            for key, field in (
                ('declined_or_withdrawn', 'filtered_declined_or_withdrawn'),
                ('schedule_conflict', 'filtered_schedule_conflict'),
                ('unavailable_or_capacity', 'filtered_unavailable_or_capacity'),
                ('skill_or_area', 'filtered_skill_or_area'),
            ):
                if key in reasons:
                    counts[field] += 1
                    break
    return counts


def build_recruitment(db, project, state, revision, reason='manual'):
    roles,edges,new_member_capacity,candidate_count,truncated=recruitment_input(db,project,state)
    result = allocate(roles, edges, new_member_capacity=new_member_capacity)
    for candidate in edges:
        candidate['id'] = str(uuid4())
    unfilled = []
    for role in roles:
        proposed = sum(item['role_id'] == role['id'] for item in result['proposals'])
        remaining = role['vacancies'] - proposed
        if remaining:
            unfilled.append({
                'role_id': role['id'], 'title': role['title'], 'places': remaining,
                'reason': 'No eligible nearby volunteers in the searched pool, or they are needed for competing roles.',
            })
    invitations = pending_invitations(db, project, state=state)
    diagnostics = pool_diagnostics(db, project, state, roles, invitations)
    return {
        **result, 'candidates': edges, 'revision': revision, 'created_at': timestamp(), 'trigger': reason,
        'unfilled': unfilled, 'candidate_count': candidate_count,
        'pool_limit': POOL_LIMIT, 'shortlist_limit': SHORTLIST_LIMIT, 'pool_truncated': truncated,
        'pool_diagnostics': diagnostics,
        'scope': 'Opted-in volunteers. Maximum effort per opportunity and recorded event overlaps are checked.',
    }


def verify_candidate(db, project, state, role, user_id, require_opt_in=True):
    user = db.get(User, user_id)
    profile_row = db.scalar(select(UserProfile).where(UserProfile.user_id == user_id).with_for_update())
    if not user or not profile_row:
        raise HTTPException(409, 'That volunteer is no longer available. Find fresh matches.')
    profile = Preferences(**profile_row.preferences).model_dump()
    if require_opt_in and not profile['matching_opt_in']:
        raise HTTPException(409, 'That volunteer has turned off matching. Find fresh matches.')
    person = person_input(project, state, user, profile, contexts(db, [user_id]), role)
    if person and requirements(state):
        evidence=valid_evidence(db,[project.owner_id],[user_id],lock=True)
        person['reviewed_skills']=reviewed_skills(state,evidence[(project.owner_id,user_id)])
        if not set(requirements(state))<=person['reviewed_skills']:
            raise HTTPException(409,'A required organization skill review is missing or expires before the work ends.')
    if not person or not fit(state, role, person):
        raise HTTPException(409, 'The skills, location, availability, or capacity have changed. Find fresh matches.')
    return user


def recovery(db, project, state, revision, actor):
    result = build_recruitment(db, project, state, revision, reason='cancellation')
    state['recruitment'] = result
    db.add(InboxMessage(
        id=str(uuid4()), recipient_id=project.owner_id, sender_id=actor.id, project_id=project.id,
        subject='A volunteer place needs attention',
        body=f"LocalHands searched for replacements and found {len(result['proposals'])} proposed invitation(s). "
             "Open your hosting panel to review the matches. Existing commitments were preserved.",
        created_at=timestamp(),
    ))
    return result
