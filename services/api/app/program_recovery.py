"""Organizer cross-program recovery preview and transactional multi-project invitation approval."""
import copy
from datetime import datetime, timedelta, timezone
from itertools import combinations
from uuid import UUID, uuid4

from fastapi import HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from .community_domain import CleanModel, Preferences, is_internal_container, normalize
from .campaign_status import is_closed
from .recurrence_waitlist import active_waitlist_holds
from .db import (
    InboxMessage,
    Membership,
    Project,
    RoleInvitation,
    SessionLocal,
    User,
    UserProfile,
    mission_organization_approved,
)
from .delivery import role_window
from .domain import ACTIVE, role_minutes
from .program_recovery_engine import (
    CandidateEdge,
    MODEL_VERSION,
    ProgramRole,
    ProgramSnapshot,
    RecoveryCandidate,
    compare_plans,
    roles_conflict,
)
from .recruitment import contexts, pending_invitations, save_search_profile, verify_candidate
from .recruitment_engine import locality_fit, overlaps, role_signature
from .role_offers import expired, invitation_deadlines, response_deadline


MAX_PROGRAMS = 6
RUN_TTL = timedelta(hours=1)


class PreviewRequest(BaseModel):
    project_ids: list[UUID] = Field(min_length=2, max_length=MAX_PROGRAMS)
    travel_buffer_minutes: int = Field(default=30, ge=0, le=120)
    max_contacts_per_volunteer: int = Field(default=1, ge=1, le=3)
    critical_role_ids: list[str] = Field(default_factory=list, max_length=40)


class ApproveRequest(BaseModel):
    anchor_project_id: UUID
    run_id: str = Field(min_length=8, max_length=80)
    plan_id: str = Field(min_length=3, max_length=40)
    expected_revisions: dict[str, int]
    response_minutes: int | None = Field(default=None, ge=30, le=10080)


def _role_key(pid: str, role_id: str) -> str:
    return f'{pid}:{role_id}'


def _venue_label(state: dict) -> str:
    loc = state.get('location') or {}
    return ', '.join(x for x in (loc.get('venue', ''), loc.get('city', '')) if x)


def _open_places(state, role, invitations, instant):
    occupied = sum(
        signup['role_id'] == role['id'] and signup['status'] in {'requested', 'confirmed', 'attended'}
        for signup in state['role_signups']
    )
    reserved = sum(inv.role_id == role['id'] for inv in invitations)
    held = active_waitlist_holds(state, role['id'], instant)
    return max(0, role['slots'] - occupied - reserved - held)


def _eligible_program(p: Project, user_id: str) -> bool:
    if p.owner_id != user_id:
        return False
    s = p.state
    if is_internal_container(s) or s.get('help_request') or s.get('microtask') or is_closed(s):
        return False
    return True


def build_program_snapshot(
    db,
    projects: list[Project],
    travel_buffer_minutes: int,
    max_contacts_per_volunteer: int,
    critical_role_ids: set[str],
    instant: datetime,
) -> ProgramSnapshot:
    program_roles: list[ProgramRole] = []
    project_states = {}
    project_pending = {}
    role_waitlist_users: dict[str, set[str]] = {}
    role_excluded_users: dict[str, set[str]] = {}
    role_diagnostics: dict[str, str] = {}

    for p in projects:
        s = normalize(p.state)
        project_states[p.id] = s
        inv = pending_invitations(db, p, state=s, at=instant)
        project_pending[p.id] = inv
        declined_rows = db.scalars(
            select(RoleInvitation).where(RoleInvitation.project_id == p.id, RoleInvitation.status == 'declined')
        ).all()
        venue = _venue_label(s)
        for r in s['roles']:
            if r.get('delivery'):
                continue
            open_places = _open_places(s, r, inv, instant)
            if open_places <= 0:
                continue
            rkey = _role_key(p.id, r['id'])
            is_critical = (
                bool(critical_role_ids & {r['id'], rkey})
                or bool(r['skills'])
                or bool(r.get('credential'))
            )
            program_roles.append(ProgramRole(
                key=rkey,
                project_id=p.id,
                project_title=s['title'],
                role_id=r['id'],
                role_title=r['title'],
                minutes=r['minutes'],
                vacancies=open_places,
                critical=is_critical,
                starts_at=s.get('starts_at'),
                ends_at=s.get('ends_at'),
                venue_label=venue,
                required_skills=tuple(sorted(set(r.get('skills', [])))),
                role_signature=role_signature(s, r),
            ))
            wl_uids = {
                e['user_id']
                for e in (s.get('waitlist') or {}).get(r['id'], {}).get('queue', [])
                if e.get('status') in {'waiting', 'offered'} and not str(e.get('user_id', '')).startswith('walkin:')
            }
            role_waitlist_users[rkey] = wl_uids
            sig = role_signature(s, r)
            ex = {
                item['user_id']
                for item in s.get('recruitment_exclusions', [])
                if item['role_id'] == r['id'] and item.get('signature') == sig
            }
            ex |= {
                sg['user_id']
                for sg in s['role_signups']
                if sg['role_id'] == r['id'] and sg['status'] == 'withdrawn' and sg.get('role_signature') == sig
            }
            ex |= {inv_row.user_id for inv_row in declined_rows if inv_row.role_id == r['id']}
            role_excluded_users[rkey] = ex

    owner_id = projects[0].owner_id
    owner = db.get(User, owner_id)
    owner_is_sandbox = bool(owner and owner.email.endswith('@sandbox.localhands.test'))
    user_profiles = db.execute(select(User, UserProfile).join(UserProfile, UserProfile.user_id == User.id).order_by(User.id)).all()
    eligible_users = []
    for u, up in user_profiles:
        if u.id == owner_id or u.email.endswith('@example.invalid'):
            continue
        if owner_is_sandbox != u.email.endswith('@sandbox.localhands.test'):
            continue
        pref = Preferences(**(up.preferences or {})).model_dump()
        if not pref['matching_opt_in'] or not pref['matching_available']:
            continue
        eligible_users.append((u, pref))

    candidate_ids = [u.id for u, _ in eligible_users]
    schedules = contexts(db, candidate_ids) if candidate_ids else {}

    candidates: list[RecoveryCandidate] = []
    edges: list[CandidateEdge] = []
    reasons_counter = {r.key: {'skill': 0, 'schedule': 0, 'capacity': 0, 'declined': 0, 'credential': 0} for r in program_roles}

    cutoff = (instant - timedelta(hours=24)).isoformat()
    contact_counts = dict(db.execute(
        select(RoleInvitation.user_id, func.count()).where(
            RoleInvitation.created_at >= cutoff, RoleInvitation.user_id.in_(candidate_ids)
        ).group_by(RoleInvitation.user_id)
    ).all())
    for u, pref in eligible_users:
        locality = ', '.join(x for x in (pref.get('city', ''), pref.get('region', '')) if x)
        remaining = int(pref['matching_capacity_minutes'])
        max_contacts = min(max_contacts_per_volunteer, 3 - contact_counts.get(u.id, 0))
        if max_contacts <= 0:
            continue
        user_has_edge = False

        for role in program_roles:
            s = project_states[role.project_id]
            rdict = next(x for x in s['roles'] if x['id'] == role.role_id)
            if rdict.get('credential'):
                reasons_counter[role.key]['credential'] += 1
                continue
            if any(sg['user_id'] == u.id and sg['status'] in {'requested', 'confirmed', 'attended'} for sg in s['role_signups']):
                continue
            if any(inv.user_id == u.id for inv in project_pending[role.project_id]):
                continue
            member = next((m for m in s['members'] if m['id'] == u.id), None)
            proj_cap = remaining
            if member:
                if not member['available'] or not member['opted_in']:
                    reasons_counter[role.key]['capacity'] += 1
                    continue
                task_load = sum(
                    t['minutes'] for t in s['tasks']
                    if any(a['task_id'] == t['id'] and a['member_id'] == u.id and a['status'] in ACTIVE for a in s['assignments'])
                )
                proj_cap = min(proj_cap, max(0, member['capacity'] - task_load - role_minutes(s, u.id)))
            if proj_cap < role.minutes:
                reasons_counter[role.key]['capacity'] += 1
                continue
            if not set(role.required_skills) <= set(pref['skills']):
                reasons_counter[role.key]['skill'] += 1
                continue
            area = locality_fit(pref, s['location'])
            if area is None:
                reasons_counter[role.key]['skill'] += 1
                continue
            if u.id in role_excluded_users.get(role.key, set()):
                reasons_counter[role.key]['declined'] += 1
                continue
            # Frozen accepted commitments + travel buffer against accepted shifts
            rw = role_window(s, rdict)
            conflict = False
            for other_pid, other in schedules.get(u.id, []):
                if other_pid == role.project_id:
                    continue
                if overlaps(rw, other):
                    conflict = True
                    break
                if travel_buffer_minutes > 0 and rw.get('starts_at') and other.get('starts_at'):
                    a_s, a_e = datetime.fromisoformat(rw['starts_at']), datetime.fromisoformat(rw['ends_at'])
                    b_s, b_e = datetime.fromisoformat(other['starts_at']), datetime.fromisoformat(other['ends_at'])
                    v1 = _venue_label(s).casefold()
                    v2 = _venue_label(other).casefold()
                    if v1 and v2 and v1 != v2 and max(a_s - b_e, b_s - a_e) < timedelta(minutes=travel_buffer_minutes):
                        conflict = True
                        break
            if conflict:
                reasons_counter[role.key]['schedule'] += 1
                continue

            waitlisted = u.id in role_waitlist_users.get(role.key, set())
            score = 60 + len(role.required_skills) * 15 + (25 if waitlisted else 0)
            if s['category'] in pref.get('interests', []):
                score += 10
            if s.get('location', {}).get('city', '').casefold() and s['location']['city'].casefold() == pref.get('city', '').casefold():
                score += 15
            why_parts = []
            if role.required_skills:
                why_parts.append(f"Skills match ({', '.join(role.required_skills)})")
            else:
                why_parts.append('Open shift fit')
            if waitlisted:
                why_parts.append('already on waitlist')
            why_parts.append('frozen accepted shifts & travel buffer checked')
            edges.append(CandidateEdge(
                role_key=role.key,
                user_id=u.id,
                fit_score=score,
                waitlisted=waitlisted,
                reason=' · '.join(why_parts),
            ))
            user_has_edge = True

        if user_has_edge:
            candidates.append(RecoveryCandidate(
                user_id=u.id,
                name=u.name,
                locality=locality,
                remaining_minutes=remaining,
                contact_limit=max_contacts,
            ))

    for role in program_roles:
        counts = reasons_counter[role.key]
        if counts['credential'] and not any(e.role_key == role.key for e in edges):
            role_diagnostics[role.key] = 'Requires manual host credential review.'
        elif any(e.role_key == role.key for e in edges):
            role_diagnostics[role.key] = 'All eligible candidates were needed for conflicting higher-priority shifts.'
        else:
            notes = []
            if counts['declined']:
                notes.append(f"{counts['declined']} excluded by decline/withdrawal")
            if counts['schedule']:
                notes.append(f"{counts['schedule']} blocked by overlapping shifts or {travel_buffer_minutes}m travel buffer")
            if counts['capacity']:
                notes.append(f"{counts['capacity']} over remaining minute capacity")
            if counts['skill']:
                if role.required_skills:
                    notes.append(f"{counts['skill']} outside area or missing {', '.join(role.required_skills)}")
                else:
                    notes.append(f"{counts['skill']} outside area")
            role_diagnostics[role.key] = '; '.join(notes) if notes else 'No opted-in neighbors match right now.'

    conflict_pairs = tuple(
        sorted(
            (a.key, b.key) if a.key < b.key else (b.key, a.key)
            for a, b in combinations(program_roles, 2)
            if roles_conflict(a, b, travel_buffer_minutes)
        )
    )
    return ProgramSnapshot(
        roles=tuple(program_roles),
        candidates=tuple(candidates),
        edges=tuple(edges),
        conflict_pairs=conflict_pairs,
        role_diagnostics=role_diagnostics,
    )


def install(app, current, persist, event, rate):
    @app.get('/v1/organizer/program-recovery/projects')
    def list_recoverable_projects(request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            instant = datetime.now(timezone.utc)
            items = []
            for p in db.scalars(select(Project).where(Project.owner_id == user.id).order_by(Project.id)).all():
                if not _eligible_program(p, user.id):
                    continue
                s = normalize(p.state)
                if s.get('demo'):
                    continue
                inv = pending_invitations(db, p, state=s, at=instant)
                roles_summary = []
                total_open = 0
                for r in s['roles']:
                    if r.get('delivery'):
                        continue
                    open_places = _open_places(s, r, inv, instant)
                    total_open += open_places
                    roles_summary.append({
                        'id': r['id'],
                        'title': r['title'],
                        'slots': r['slots'],
                        'confirmed': sum(x['role_id'] == r['id'] and x['status'] in {'confirmed', 'attended'} for x in s['role_signups']),
                        'open_places': open_places,
                        'skills': r['skills'],
                        'minutes': r['minutes'],
                    })
                withdrawn = sum(1 for x in s['role_signups'] if x['status'] == 'withdrawn')
                items.append({
                    'id': p.id,
                    'revision': p.revision,
                    'title': s['title'],
                    'starts_at': s.get('starts_at'),
                    'ends_at': s.get('ends_at'),
                    'timezone': s['timezone'],
                    'venue': _venue_label(s),
                    'open_places': total_open,
                    'withdrawn_count': withdrawn,
                    'roles': roles_summary,
                })
            return {'items': items}

    @app.post('/v1/organizer/program-recovery/preview')
    def preview_program_recovery(body: PreviewRequest, request: Request):
        pids = [str(pid) for pid in body.project_ids]
        if len(set(pids)) != len(pids):
            raise HTTPException(422, 'Select distinct community events or goals.')
        with SessionLocal() as db:
            user = current(request, db)
            rate(('program-recovery-preview', user.id), 15, 600)
            projects = [db.get(Project, pid) for pid in sorted(pids)]
            if any(p is None or not _eligible_program(p, user.id) or bool(p.state.get('demo')) for p in projects):
                raise HTTPException(404, 'Select your active community events or goals.')
            instant = datetime.now(timezone.utc)
            snapshot = build_program_snapshot(
                db, projects, body.travel_buffer_minutes, body.max_contacts_per_volunteer, set(body.critical_role_ids), instant,
            )
            plans = compare_plans(snapshot)
            anchor = projects[0]
            run_id = str(uuid4())
            expected_rev = anchor.revision
            post_revisions = {p.id: p.revision for p in projects}
            post_revisions[anchor.id] = expected_rev + 1
            run_record = {
                'id': run_id,
                'model_version': MODEL_VERSION,
                'snapshot_hash': snapshot.digest,
                'critical_role_ids': sorted(body.critical_role_ids),
                'created_at': instant.isoformat(),
                'expires_at': (instant + RUN_TTL).isoformat(),
                'travel_buffer_minutes': body.travel_buffer_minutes,
                'max_contacts_per_volunteer': body.max_contacts_per_volunteer,
                'revisions': post_revisions,
                'plans': plans,
            }
            mut_state = normalize(copy.deepcopy(anchor.state))
            mut_state['program_recovery'] = run_record
            event(mut_state, user, f'compared {len(projects)} program recovery plans')
            persist(db, anchor, mut_state, expected_rev)
            return {
                'run_id': run_id,
                'anchor_project_id': anchor.id,
                'revisions': post_revisions,
                'expires_at': run_record['expires_at'],
                'travel_buffer_minutes': body.travel_buffer_minutes,
                'max_contacts_per_volunteer': body.max_contacts_per_volunteer,
                'plans': plans,
            }

    @app.post('/v1/organizer/program-recovery/approve')
    def approve_program_recovery(body: ApproveRequest, request: Request):
        anchor_id = str(body.anchor_project_id)
        with SessionLocal() as db:
            user = current(request, db)
            rate(('program-recovery-approve', user.id), 12, 600)
            anchor = db.get(Project, anchor_id)
            if not anchor or not _eligible_program(anchor, user.id):
                raise HTTPException(404, 'Program recovery anchor project not found.')
            run = anchor.state.get('program_recovery')
            if not run or run.get('id') != body.run_id:
                raise HTTPException(409, 'Program recovery proposal is missing or superseded. Run a fresh comparison.')
            instant = datetime.now(timezone.utc)
            if datetime.fromisoformat(run['expires_at']) <= instant:
                raise HTTPException(409, 'Program recovery preview expired. Compare fresh plans first.')
            plan = next((p for p in run.get('plans', []) if p['id'] == body.plan_id), None)
            if not plan:
                raise HTTPException(404, 'Selected recovery plan not found.')
            proposals = plan.get('proposals', [])
            if not proposals:
                raise HTTPException(409, 'This plan has no feasible invitations to send.')

            # Check ALL projects involved in the run (including anchor and every proposed project) in sorted lock order
            run_revs: dict[str, int] = run.get('revisions', {})
            for pid, expected in run_revs.items():
                if body.expected_revisions.get(pid) != expected:
                    raise HTTPException(409, 'One or more programs changed since this preview. Refresh and re-run comparison.')

            lock_pids = sorted(set(run_revs.keys()) | {pr['project_id'] for pr in proposals})
            locked_projects = {
                pid: db.get(Project, pid, with_for_update=True)
                for pid in lock_pids
            }
            for pid, p in locked_projects.items():
                if not p or not _eligible_program(p, user.id) or p.revision != run_revs.get(pid):
                    raise HTTPException(409, 'One or more programs changed concurrently. Compare fresh recovery plans first.')

            lock_uids = sorted({pr['user_id'] for pr in proposals})
            for uid in lock_uids:
                db.get(UserProfile, uid, with_for_update=True)

            refreshed = build_program_snapshot(
                db, list(locked_projects.values()), run['travel_buffer_minutes'],
                run['max_contacts_per_volunteer'], set(run.get('critical_role_ids', [])), instant,
            )
            if refreshed.digest != run['snapshot_hash']:
                raise HTTPException(409, 'Volunteer availability or open places changed. Compare fresh plans first.')

            states = {pid: normalize(copy.deepcopy(p.state)) for pid, p in locked_projects.items()}
            added_minutes: dict[str, int] = {}
            sent = []
            for pr in proposals:
                pid = pr['project_id']
                p = locked_projects[pid]
                s = states[pid]
                role = next((r for r in s['roles'] if r['id'] == pr['role_id']), None)
                if not role or role_signature(s, role) != pr['role_signature']:
                    db.rollback()
                    raise HTTPException(409, f"Role {pr['role_title']} changed before invitations could be sent.")
                pending = pending_invitations(db, p, state=s, at=instant)
                if _open_places(s, role, pending, instant) == 0 or any(item.user_id == pr['user_id'] for item in pending):
                    db.rollback()
                    raise HTTPException(409, f"A place or invitation for {pr['role_title']} changed concurrently.")
                recipient = verify_candidate(db, p, s, role, pr['user_id'])
                prof = Preferences(**(db.get(UserProfile, recipient.id).preferences or {})).model_dump()
                used = added_minutes.get(recipient.id, 0) + role['minutes']
                if used > prof['matching_capacity_minutes']:
                    db.rollback()
                    raise HTTPException(409, f"{recipient.name} no longer has enough remaining capacity across selected shifts.")
                added_minutes[recipient.id] = used
                try:
                    expires_at = response_deadline(role_window(s, role), instant, body.response_minutes)
                except ValueError as exc:
                    db.rollback()
                    raise HTTPException(409, str(exc)) from None
                invitation = RoleInvitation(
                    id=str(uuid4()),
                    project_id=pid,
                    user_id=recipient.id,
                    role_id=role['id'],
                    role_signature=pr['role_signature'],
                    status='invited',
                    created_at=instant.isoformat(),
                )
                db.add(invitation)
                s.setdefault('role_invite_reservations', []).append({
                    'id': invitation.id,
                    'user_id': recipient.id,
                    'role_id': role['id'],
                    'minutes': role['minutes'],
                    'expires_at': expires_at,
                    'program_recovery_run_id': run['id'],
                })
                db.add(InboxMessage(
                    id=str(uuid4()),
                    recipient_id=recipient.id,
                    sender_id=user.id,
                    project_id=pid,
                    subject=f"Program recovery invitation: {role['title'][:90]}",
                    body=f"Your skills fit {role['title']} at {s['title']}. Open Invitations to accept or decline before the response deadline.",
                    created_at=instant.isoformat(),
                ))
                event(s, user, f"sent program recovery invitation to {recipient.name} for {role['title']}")
                sent.append({'invitation_id': invitation.id, 'project_id': pid, 'role_id': role['id'], 'user_id': recipient.id})

            # Clear stale preview on anchor and commit all modified projects atomically
            states[anchor_id]['program_recovery'] = None
            from sqlalchemy import update
            for pid in sorted(set(states.keys())):
                p = locked_projects[pid]
                expected_rev = run_revs.get(pid, p.revision)
                res = db.execute(
                    update(Project)
                    .where(Project.id == pid, Project.revision == expected_rev)
                    .values(state=states[pid], revision=expected_rev + 1)
                )
                if not res.rowcount:
                    db.rollback()
                    raise HTTPException(409, 'Concurrent update prevented sending the recovery plan. Refresh and try again.')
            db.commit()
            return {'ok': True, 'sent_count': len(sent), 'invitations': sent}
