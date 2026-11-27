"""Private service evidence and exports over the canonical contribution ledger."""
import copy
import csv
import hashlib
import io
import json
import secrets
import uuid
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select, update

from .community_domain import normalize, badges, is_internal_container, generate_private_code
from .db import SessionLocal, Project, Membership, User, UserProfile, Contribution, InboxMessage, BadgeAward, ResourceOrganization, RoleInvitation, resource_map_available
from .domain import ACTIVE, role_minutes
from .recognition import MIN_VERIFIED_MINUTES, record_contribution, totals
from .recurrence_waitlist import active_waitlist_holds
from .role_offers import expired, invitation_deadlines
from . import event_staff


def fail(message, status=422):
    raise HTTPException(status, message)


def _require_checkin_window(db, p, s, user_id, instant):
    if event_staff.role_for(db, p, user_id) == 'check_in' and s.get('starts_at') and s.get('ends_at'):
        if not datetime.fromisoformat(s['starts_at']) - timedelta(hours=1) <= instant <= datetime.fromisoformat(s['ends_at']) + timedelta(hours=6):
            fail('Check-in access opens one hour before the event and closes six hours after it ends.', 409)


def stamp():
    return datetime.now(timezone.utc).isoformat()


def tracking(state):
    return state.setdefault('service_tracking', {'attendance': [], 'claims': [], 'records': {}, 'audit': [], 'requests': {}})


def source_key(project, user_id):
    return f"{'help' if project.state.get('help_request') else 'attendance'}:{project.id}:{user_id}"


def service_date(state, recorded_at):
    return datetime.fromisoformat(state.get('starts_at') or recorded_at).astimezone(ZoneInfo(state['timezone'])).date().isoformat()


def audit(state, user, action, recipient, before=None, after=None, reason=''):
    tracking(state)['audit'].append(dict(id=str(uuid.uuid4()), actor_id=user.id, action=action,
        user_id=recipient, previous_minutes=before, minutes=after, reason=reason, at=stamp()))


def lock_volunteer(db, user_id):
    # A real write also serializes SQLite time approvals across different projects.
    # PostgreSQL locks the recipient row until the project/ledger transaction commits.
    db.execute(update(UserProfile).where(UserProfile.user_id == user_id).values(user_id=UserProfile.user_id))


def time_record(db, contribution, project):
    state = normalize(project.state)
    verifier = db.get(User, contribution.recorded_by)
    organization = db.get(ResourceOrganization, project.owner_id) if resource_map_available(db) else None
    if contribution.source_key.startswith('outside:'):
        claim_id = contribution.source_key.split(':', 1)[1]
        claim = next((c for c in state.get('outside_claims', []) if c['id'] == claim_id), {})
        return dict(
            id=contribution.id, project_id=project.id, revision=project.revision,
            claim_id=claim_id, kind='outside',
            title=claim.get('activity_title', state['title']), role='Outside service',
            host=organization.name if organization else claim.get('organization_name', 'Partner organization'),
            verifier=verifier.name if verifier else 'Reviewer',
            service_date=claim.get('service_date') or service_date(state, contribution.created_at),
            timezone=claim.get('timezone', state['timezone']),
            minutes=contribution.minutes, status=claim.get('receipt_status', 'verified'),
            reviewed_at=claim.get('reviewed_at', contribution.created_at),
            can_dispute=True, corrections=claim.get('corrections', 0), user_id=contribution.user_id,
        )
    meta = state.get('service_tracking', {}).get('records', {}).get(contribution.source_key, {})
    signup = next((row for row in state['role_signups'] if row['user_id'] == contribution.user_id and row['status'] == 'attended'), None)
    role = next((row for row in state['roles'] if signup and row['id'] == signup['role_id']), None)
    return dict(id=contribution.id, project_id=project.id, revision=project.revision, title=state['title'], role=role['title'] if role else 'Community service',
        host=organization.name if organization else state['members'][0]['name'], verifier=verifier.name if verifier else 'Host',
        service_date=meta.get('service_date') or service_date(state, contribution.created_at), timezone=state['timezone'],
        minutes=contribution.minutes, status=meta.get('status', 'verified'), reviewed_at=meta.get('reviewed_at', contribution.created_at),
        can_dispute=contribution.source_key.startswith(('attendance:', 'help:')) and not state.get('microtask'),
        corrections=meta.get('corrections', 0), user_id=contribution.user_id)


def verify_time(db, project, state, host, signup, minutes, *, reason='', correcting=False, day=None):
    """Used by both legacy attendance and the new roster. Caller commits revision atomically."""
    event_staff.require(db, project, host.id, 'hours')
    if str(signup.get('user_id', '')).startswith('walkin:'):
        fail('Walk-in arrival entries track onsite attendance only unless linked to a registered account.', 409)
    if signup['user_id'] in {host.id, project.owner_id}:
        fail('Staff cannot award themselves or the event owner contribution credit.', 403)
    if state.get('microtask') or next((r for r in state['roles'] if r['id'] == signup['role_id']), {}).get('delivery'):
        fail('Use the deliverable or handoff review for this role.', 409)
    if state['starts_at'] and datetime.fromisoformat(state['starts_at']) > datetime.now(timezone.utc):
        fail('Attendance can be confirmed after the event starts.')
    maximum = 240 if state.get('help_request') else 1440
    if type(minutes) is not int or not MIN_VERIFIED_MINUTES <= minutes <= maximum:
        fail(f'Confirm between {MIN_VERIFIED_MINUTES} and {maximum} whole minutes.')
    if signup['status'] not in ({'attended'} if correcting else {'confirmed'}):
        fail('Confirm the place before recording attendance, or use correction for verified work.', 409)
    if correcting and (not isinstance(reason, str) or not 5 <= len(reason.strip()) <= 500):
        fail('Explain the correction in 5–500 characters.')
    key = source_key(project, signup['user_id'])
    lock_volunteer(db, signup['user_id'])
    existing = db.scalar(select(Contribution).where(Contribution.source_key == key))
    if existing and not correcting:
        fail('This contribution has already been confirmed.', 409)
    if correcting and not existing:
        fail('No verified contribution exists to correct.', 409)
    evidence = tracking(state)
    latest = next((row for row in reversed(evidence['attendance']) if row['signup_id'] == signup['id']), None)
    if not correcting and latest and latest['action'] in {'no_show', 'excused'}:
        fail('A no-show or excused participant cannot receive hours. Correct attendance first.', 409)
    day = day or evidence['records'].get(key, {}).get('service_date') or service_date(state, stamp())
    if correcting and day != (evidence['records'].get(key, {}).get('service_date') or service_date(state, existing.created_at)):
        fail('Time corrections retain the original service date. Submit a separate dated claim when appropriate.', 409)
    try:
        parsed = date.fromisoformat(day)
    except (ValueError, TypeError):
        fail('Choose a valid service date.')
    if parsed > datetime.now(ZoneInfo(state['timezone'])).date():
        fail('Service time cannot be credited in the future.')
    if state['starts_at'] and day != service_date(state, stamp()):
        fail('Use the event’s local service date.')
    daily = 0
    for contribution, other in db.execute(select(Contribution, Project).join(Project, Project.id == Contribution.project_id).where(
            Contribution.user_id == signup['user_id'], Contribution.minutes > 0, Contribution.source_key != key)):
        if time_record(db, contribution, other)['service_date'] == day:
            daily += contribution.minutes
    if daily + minutes > 1440:
        fail('These records would exceed 24 hours of service on one date. Review the existing entries.', 409)
    member = next(m for m in state['members'] if m['id'] == signup['user_id'])
    tasks = sum(t['minutes'] for t in state['tasks'] if any(a['task_id'] == t['id'] and a['member_id'] == signup['user_id'] and a['status'] in ACTIVE for a in state['assignments']))
    current = signup.get('verified_minutes', next(r['minutes'] for r in state['roles'] if r['id'] == signup['role_id']))
    if tasks + role_minutes(state, signup['user_id']) + minutes - current > member['capacity']:
        fail('These actual minutes exceed the volunteer’s project capacity. Resolve that conflict first.', 409)
    before = existing.minutes if existing else None
    at = stamp()
    if not state['demo']:
        if existing:
            existing.minutes = minutes
            existing.attendance = 0 if state.get('help_request') else 1
            existing.recorded_by = host.id
            db.flush()
            for badge in badges(**totals(db, signup['user_id'])):
                if badge['earned'] and not db.get(BadgeAward, (signup['user_id'], badge['id'])):
                    db.add(BadgeAward(user_id=signup['user_id'], badge_id=badge['id'], project_id=project.id, earned_at=at))
        else:
            record_contribution(db, Contribution(id=str(uuid.uuid4()), source_key=key, user_id=signup['user_id'], project_id=project.id,
                recorded_by=host.id, minutes=minutes, points=0, attendance=0 if state.get('help_request') else 1, created_at=at))
    meta = evidence['records'].get(key, {})
    evidence['records'][key] = dict(service_date=day, status='corrected' if correcting else 'verified', reviewed_at=at,
        corrections=meta.get('corrections', 0) + int(correcting))
    audit(state, host, 'correct' if correcting else 'verify', signup['user_id'], before, minutes, reason)
    signup.update(status='attended', verified_minutes=minutes)
    evidence['attendance'].append(dict(id=str(uuid.uuid4()), signup_id=signup['id'], action='present', at=at, actor_id=host.id, source='host_verification'))
    for claim in evidence['claims']:
        if claim['user_id'] == signup['user_id'] and claim['status'] in {'submitted', 'needs_changes'}:
            claim.update(status='approved', reviewed_at=at, verified_minutes=minutes, reviewed_by=host.id)


def safe_cell(value):
    value = str(value if value is not None else '')
    # Check after whitespace, including Unicode, to protect spreadsheet imports.
    return "'" + value if value.lstrip().startswith(('=', '+', '-', '@')) or value.startswith(('\t', '\r', '\n')) else value


def csv_response(headers, rows, filename):
    stream = io.StringIO(newline='')
    writer = csv.writer(stream)
    writer.writerow(headers)
    writer.writerows([[safe_cell(cell) for cell in row] for row in rows])
    return Response('\ufeff' + stream.getvalue(), media_type='text/csv; charset=utf-8',
        headers={'Content-Disposition': f'attachment; filename="{filename}"'})


def my_records(db, user):
    return [time_record(db, contribution, project) for contribution, project in db.execute(
        select(Contribution, Project).join(Project, Project.id == Contribution.project_id).where(
            Contribution.user_id == user.id, ~Project.state['demo'].as_boolean(),
            (Contribution.minutes > 0) | Contribution.source_key.like('attendance:%') | Contribution.source_key.like('help:%') | Contribution.source_key.like('outside:%')
        ).order_by(Contribution.created_at.desc()))]


def host_view(db, project):
    state = normalize(project.state)
    evidence = state.get('service_tracking', {})
    events = evidence.get('attendance', [])
    contributions = list(db.scalars(select(Contribution).where(Contribution.project_id == project.id)))
    rows = []
    for signup in state['role_signups']:
        latest = next((row for row in reversed(events) if row['signup_id'] == signup['id']), None)
        contribution = next((row for row in contributions if row.user_id == signup['user_id'] and row.source_key == source_key(project, signup['user_id'])), None)
        role = next((row for row in state['roles'] if row['id'] == signup['role_id']), {})
        record = time_record(db, contribution, project) if contribution else None
        safe_signup = {k: v for k, v in signup.items() if k != 'private_code'}
        is_walkin = str(signup.get('user_id', '')).startswith('walkin:')
        rows.append(dict(**safe_signup, role_title=role.get('title', 'Role'), attendance=latest['action'] if latest else ('present' if signup['status'] == 'attended' else 'unrecorded'),
            attendance_at=latest['at'] if latest else None, minutes=contribution.minutes if contribution else 0,
            record=record, can_verify=not is_walkin and not state.get('microtask') and not role.get('delivery')))
    from .inventory import supply_quantities
    from .kits import projection
    kits = projection(state)
    people = {row['user_id'] for row in rows if row['status'] in {'requested', 'confirmed', 'attended'}}
    return dict(id=project.id, revision=project.revision, title=state['title'], rows=rows, claims=evidence.get('claims', []),
        audit=evidence.get('audit', []), totals=dict(registered=len(people), confirmed=len({row['user_id'] for row in rows if row['status'] in {'confirmed', 'attended'}}),
            attended=len({row['user_id'] for row in rows if row['attendance'] in {'present', 'checked_out'}}),
            verified_minutes=sum(c.minutes for c in contributions), goods_received=sum(item['received'] for item in supply_quantities(state).values()), kits_completed=kits['assembled'] if kits else 0))


def _checkin_view(state, instant=None):
    session = (state.get('service_tracking') or {}).get('checkin_session')
    if not session:
        return None
    if datetime.fromisoformat(session['expires_at']) <= (instant or datetime.now(timezone.utc)):
        return None
    return {'code': session['code'], 'token': session['token'], 'expires_at': session['expires_at']}


def service_view(db, project, user):
    event_staff.require(db, project, user.id, 'roster')
    view = host_view(db, project)
    caps = event_staff.capabilities(db, project, user.id)
    view['capabilities'] = caps
    if caps['role'] == 'check_in':
        keys = {'id', 'name', 'role_id', 'status', 'role_title', 'attendance', 'attendance_at'}
        view['rows'] = [{key: value for key, value in row.items() if key in keys} for row in view['rows']]
        view['totals'] = {key: value for key, value in view['totals'].items() if key in {'registered', 'confirmed', 'attended'}}
        view['claims'], view['audit'] = [], []
    else:
        for row in view['rows']:
            role = next((r for r in project.state['roles'] if r['id'] == row['role_id']), {})
            row['can_confirm'] = bool(row['status'] == 'requested' and (caps['role'] == 'owner' or not (role.get('credential') or role.get('delivery') or project.state.get('microtask'))))
            row['can_verify'] = row['can_verify'] and row['user_id'] not in {user.id, project.owner_id}
        if caps['role'] == 'coordinator':
            keys = {'id', 'user_id', 'name', 'role_id', 'status', 'role_title', 'attendance', 'attendance_at', 'minutes', 'record', 'can_verify', 'can_confirm', 'verified_minutes'}
            view['rows'] = [{key: value for key, value in row.items() if key in keys} for row in view['rows']]
    view['checkin_session'] = _checkin_view(normalize(project.state))
    return view


class CheckInRequest(BaseModel):
    code: str = Field(default='', max_length=32)
    token: str = Field(default='', max_length=64)


class ArrivalCheckInRequest(BaseModel):
    private_code: str = Field(min_length=4, max_length=24)


class WalkInRequest(BaseModel):
    role_id: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=2, max_length=80)
    contact_note: str = Field(default='', max_length=160)
    join_waitlist_if_full: bool = False
    request_key: str = Field(min_length=8, max_length=100)


class ServiceAction(BaseModel):
    revision: int = Field(ge=0)
    action: str = Field(max_length=40)
    data: dict = Field(default_factory=dict)
    request_key: str = Field(min_length=8, max_length=100)


def install(app, current, get_project, persist, event, organizer, rate):
    @app.get('/v1/me/service')
    def my_service(request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            records = my_records(db, user)
            claims, choices = [], []
            projects = db.scalars(select(Project).join(Membership).where(Membership.user_id == user.id))
            for project in projects:
                s = normalize(project.state)
                if s['demo'] or is_internal_container(s):
                    continue
                for claim in s.get('service_tracking', {}).get('claims', []):
                    if claim['user_id'] == user.id:
                        claims.append({**claim, 'project_id': project.id, 'title': s['title'], 'host': s['members'][0]['name'], 'revision': project.revision})
                for signup in s['role_signups']:
                    role = next((r for r in s['roles'] if r['id'] == signup['role_id']), {})
                    if signup['user_id'] == user.id and signup['status'] == 'confirmed' and project.owner_id != user.id and not s.get('microtask') and not role.get('delivery'):
                        choices.append(dict(id=project.id, revision=project.revision, title=s['title'], signup_id=signup['id'], service_date=service_date(s, stamp()), scheduled=bool(s['starts_at'])))
            from .outside_service import volunteer_outside_claims
            outside = volunteer_outside_claims(db, user.id)
            pending_total = sum(row['minutes'] for row in claims if row['status'] == 'submitted') + sum(
                row['minutes'] for row in outside if row['status'] == 'submitted'
            )
            return dict(name=user.name, records=records, claims=claims, outside_claims=outside, choices=choices,
                verified_minutes=sum(row['minutes'] for row in records), pending_minutes=pending_total)

    @app.get('/v1/me/service.csv')
    def passport_csv(request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            return csv_response(['volunteer', 'opportunity', 'role', 'service_date_local', 'minutes', 'status', 'host', 'verifier', 'reviewed_at', 'record_id'],
                [[user.name, r['title'], r['role'], r['service_date'], r['minutes'], r['status'], r['host'], r['verifier'], r['reviewed_at'], r['id']] for r in my_records(db, user)], 'localhands-service-passport.csv')

    @app.get('/v1/projects/{pid}/service')
    def service_roster(pid: str, request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            project = db.get(Project, pid)
            if not project:
                fail('Event not found.', 404)
            return service_view(db, project, user)

    @app.post('/v1/projects/{pid}/checkin-token')
    def start_checkin_code(pid: str, request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            rate(('checkin-token', user.id), 30, 3600)
            p = db.get(Project, pid)
            if not p:
                fail('Event not found.', 404)
            event_staff.require(db, p, user.id, 'attendance')
            s = normalize(copy.deepcopy(p.state))
            from .campaign_status import is_closed
            if is_internal_container(s) or s.get('demo') or s.get('microtask') or is_closed(s):
                fail('Onsite check-in codes are available on active community events and goals.', 409)
            alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
            code = 'LH-' + ''.join(secrets.choice(alphabet) for _ in range(4))
            token = secrets.token_urlsafe(18)
            expires_at = (datetime.now(timezone.utc) + timedelta(minutes=15)).isoformat()
            evidence = tracking(s)
            evidence['checkin_session'] = {
                'code': code,
                'token': token,
                'expires_at': expires_at,
                'issued_by': user.id,
                'issued_at': stamp(),
            }
            audit(s, user, 'checkin_code_issued', user.id, reason='Started 15-minute onsite check-in code')
            event(s, user, 'started a 15-minute onsite check-in code')
            persist(db, p, s, p.revision)
            return {'code': code, 'token': token, 'expires_at': expires_at}

    @app.post('/v1/projects/{pid}/checkin')
    def self_checkin(pid: str, body: CheckInRequest, request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            rate(('checkin', user.id), 15, 600)
            p = db.get(Project, pid)
            if not p:
                fail('Event not found.', 404)
            s = normalize(copy.deepcopy(p.state))
            from .campaign_status import is_closed
            if is_internal_container(s) or s.get('demo') or s.get('microtask') or is_closed(s):
                fail('Self check-in is not active for this opportunity.', 409)
            signup = next((r for r in s['role_signups'] if r['user_id'] == user.id and r['status'] == 'confirmed'), None)
            if not signup:
                fail('Only confirmed volunteers for this opportunity can check in.', 403)
            evidence = tracking(s)
            session = evidence.get('checkin_session')
            instant = datetime.now(timezone.utc)
            if not session or datetime.fromisoformat(session['expires_at']) <= instant:
                fail('No active onsite check-in code. Ask your event organizer to start or refresh the code.', 409)
            submitted_code = body.code.strip().upper()
            submitted_token = body.token.strip()
            code_ok = bool(submitted_code) and secrets.compare_digest(submitted_code, session['code'].upper())
            token_ok = bool(submitted_token) and secrets.compare_digest(submitted_token, session['token'])
            if not (code_ok or token_ok):
                fail('That check-in code does not match the active event code.', 403)
            latest = next((r for r in reversed(evidence['attendance']) if r['signup_id'] == signup['id']), None)
            if latest and latest['action'] in {'present', 'checked_out'}:
                return {'ok': True, 'already_checked_in': True, 'status': latest['action'], 'checked_in_at': latest['at']}
            at = stamp()
            evidence['attendance'].append({
                'id': str(uuid.uuid4()),
                'signup_id': signup['id'],
                'action': 'present',
                'at': at,
                'actor_id': user.id,
                'source': 'self_checkin',
            })
            audit(s, user, 'self_check_in', user.id)
            event(s, user, 'checked in onsite with event code')
            persist(db, p, s, p.revision)
            return {'ok': True, 'already_checked_in': False, 'status': 'present', 'checked_in_at': at}

    @app.post('/v1/projects/{pid}/arrival-station/start')
    def start_arrival_station(pid: str, request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            p = db.get(Project, pid)
            if not p:
                fail('Event not found.', 404)
            event_staff.require(db, p, user.id, 'attendance')
            s = normalize(p.state)
            from .campaign_status import is_closed
            if is_internal_container(s) or s.get('demo') or s.get('microtask') or is_closed(s):
                fail('Arrival Station is available on active community events and goals.', 409)
            instant = datetime.now(timezone.utc)
            _require_checkin_window(db, p, s, user.id, instant)
            deadlines = invitation_deadlines(s)
            pending = [
                row for row in db.scalars(select(RoleInvitation).where(
                    RoleInvitation.project_id == p.id, RoleInvitation.status == 'invited',
                )) if not expired(deadlines.get(row.id), instant)
            ]
            roles_out = []
            for r in s['roles']:
                if r.get('delivery'):
                    continue
                occupied = (
                    sum(x['role_id'] == r['id'] and x['status'] in {'confirmed', 'attended'} for x in s['role_signups'])
                    + sum(inv.role_id == r['id'] for inv in pending)
                    + active_waitlist_holds(s, r['id'], instant)
                )
                roles_out.append({
                    'id': r['id'],
                    'title': r['title'],
                    'slots': r['slots'],
                    'remaining': max(0, r['slots'] - occupied),
                })
            # Intentionally zero volunteer PII or roster details exposed to the shared arrival screen.
            return {
                'project_id': p.id,
                'title': s['title'],
                'starts_at': s.get('starts_at'),
                'timezone': s['timezone'],
                'roles': roles_out,
            }

    @app.post('/v1/projects/{pid}/arrival-station/checkin')
    def station_checkin(pid: str, body: ArrivalCheckInRequest, request: Request):
        submitted = body.private_code.strip().upper()
        with SessionLocal() as db:
            user = current(request, db)
            rate(('station-checkin', user.id), 45, 600)
            p = db.get(Project, pid)
            if not p:
                fail('Event not found.', 404)
            event_staff.require(db, p, user.id, 'attendance')
            s = normalize(copy.deepcopy(p.state))
            from .campaign_status import is_closed
            if is_internal_container(s) or s.get('demo') or s.get('microtask') or is_closed(s):
                fail('Arrival Station is inactive for this opportunity.', 409)
            _require_checkin_window(db, p, s, user.id, datetime.now(timezone.utc))
            matched = None
            for row in s['role_signups']:
                code = str(row.get('private_code') or '').strip().upper()
                if row.get('status') in {'confirmed', 'attended'} and code and secrets.compare_digest(submitted, code):
                    matched = row
                    break
            if not matched:
                fail('Private code was not recognized for this event.', 403)
            role = next((r for r in s['roles'] if r['id'] == matched['role_id']), {})
            evidence = tracking(s)
            latest = next((r for r in reversed(evidence['attendance']) if r['signup_id'] == matched['id']), None)
            if latest and latest['action'] in {'present', 'checked_out'}:
                return {
                    'ok': True,
                    'mode': 'checked_in',
                    'already_checked_in': True,
                    'role_title': role.get('title', 'Volunteer'),
                    'status': latest['action'],
                }
            at = stamp()
            evidence['attendance'].append({
                'id': str(uuid.uuid4()),
                'signup_id': matched['id'],
                'action': 'present',
                'at': at,
                'actor_id': user.id,
                'source': 'arrival_station',
            })
            audit(s, user, 'station_check_in', matched['user_id'])
            event(s, user, 'recorded an arrival via shared Arrival Station')
            persist(db, p, s, p.revision)
            return {
                'ok': True,
                'mode': 'checked_in',
                'already_checked_in': False,
                'role_title': role.get('title', 'Volunteer'),
                'status': 'present',
            }

    @app.post('/v1/projects/{pid}/arrival-station/walkin')
    def station_walkin(pid: str, body: WalkInRequest, request: Request):
        clean_name = body.name.strip()
        if len(clean_name) < 2:
            fail('Enter the walk-in volunteer’s name.')
        with SessionLocal() as db:
            user = current(request, db)
            rate(('station-walkin', user.id), 30, 600)
            p = db.get(Project, pid)
            if not p:
                fail('Event not found.', 404)
            event_staff.require(db, p, user.id, 'attendance')
            from .campaign_status import is_closed
            req_key = f'walkin:{user.id}:{body.request_key}'
            req_digest = hashlib.sha256(json.dumps({
                'role_id': body.role_id, 'name': clean_name, 'waitlist': body.join_waitlist_if_full,
            }, sort_keys=True).encode()).hexdigest()

            for _ in range(3):
                db.expire_all()
                p = db.get(Project, pid, with_for_update=True)
                s = normalize(copy.deepcopy(p.state))
                if is_internal_container(s) or s.get('demo') or s.get('microtask') or is_closed(s):
                    fail('Walk-in registration is unavailable for this opportunity.', 409)
                evidence = tracking(s)
                if req_key in evidence['requests']:
                    saved_req = evidence['requests'][req_key]
                    saved_digest = saved_req if isinstance(saved_req, str) else saved_req.get('digest')
                    if saved_digest != req_digest:
                        fail('Use a new request key for a different walk-in registration.', 409)
                    return {
                        'ok': True,
                        'replayed': True,
                        'mode': saved_req.get('mode', 'confirmed') if isinstance(saved_req, dict) else 'confirmed',
                        'role_title': saved_req.get('role_title', 'Volunteer') if isinstance(saved_req, dict) else 'Volunteer',
                    }
                role = next((r for r in s['roles'] if r['id'] == body.role_id), None)
                if not role or role.get('delivery'):
                    fail('Volunteer role not found.', 404)
                instant = datetime.now(timezone.utc)
                _require_checkin_window(db, p, s, user.id, instant)
                deadlines = invitation_deadlines(s)
                pending_count = sum(
                    1 for item in db.scalars(select(RoleInvitation).where(
                        RoleInvitation.project_id == p.id, RoleInvitation.role_id == role['id'], RoleInvitation.status == 'invited',
                    )) if not expired(deadlines.get(item.id), instant)
                )
                confirmed_count = sum(x['role_id'] == role['id'] and x['status'] in {'confirmed', 'attended'} for x in s['role_signups'])
                held_count = active_waitlist_holds(s, role['id'], instant)
                open_places = max(0, role['slots'] - confirmed_count - pending_count - held_count)
                at = stamp()
                if open_places > 0:
                    walkin_uid = f'walkin:{uuid.uuid4()}'
                    walkin_sid = str(uuid.uuid4())
                    private_code = generate_private_code()
                    s['role_signups'].append({
                        'id': walkin_sid,
                        'user_id': walkin_uid,
                        'name': clean_name,
                        'role_id': role['id'],
                        'status': 'confirmed',
                        'source': 'walkin_station',
                        'walkin_contact_note': body.contact_note.strip(),
                        'created_at': at,
                        'private_code': private_code,
                    })
                    evidence['attendance'].append({
                        'id': str(uuid.uuid4()),
                        'signup_id': walkin_sid,
                        'action': 'present',
                        'at': at,
                        'actor_id': user.id,
                        'source': 'walkin_station',
                    })
                    mode = 'confirmed'
                    audit(s, user, 'walkin_confirmed', user.id, reason=f"{clean_name} · {role['title']}")
                    event(s, user, f"registered a walk-in participant for {role['title']}")
                elif body.join_waitlist_if_full:
                    wl = s.setdefault('waitlist', {}).setdefault(role['id'], {'queue': [], 'handoff': 'waitlist_active'})
                    wl['queue'].append({
                        'id': str(uuid.uuid4()),
                        'user_id': f'walkin:{uuid.uuid4()}',
                        'name': clean_name,
                        'contact_note': body.contact_note.strip(),
                        'source': 'walkin_station',
                        'joined_at': at,
                        'status': 'waiting',
                        'offered_at': None,
                        'expires_at': None,
                    })
                    mode = 'waitlisted'
                    audit(s, user, 'walkin_waitlisted', user.id, reason=f"{clean_name} · {role['title']}")
                    event(s, user, f"added a walk-in participant to the {role['title']} waitlist")
                else:
                    fail('All places for this role are currently filled.', 409)
                evidence['requests'][req_key] = {'digest': req_digest, 'mode': mode, 'role_title': role['title']}
                res = db.execute(
                    update(Project)
                    .where(Project.id == p.id, Project.revision == p.revision)
                    .values(state=s, revision=p.revision + 1)
                )
                if res.rowcount:
                    db.commit()
                    return {'ok': True, 'replayed': False, 'mode': mode, 'role_title': role['title']}
                db.rollback()
            fail('This event roster changed concurrently. Refresh Arrival Station and try again.', 409)

    @app.get('/v1/projects/{pid}/service.csv')
    def roster_csv(pid: str, request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            project = db.get(Project, pid)
            if not project:
                fail('Event not found.', 404)
            event_staff.require(db, project, user.id, 'export')
            view = host_view(db, project)
            return csv_response(['volunteer', 'opportunity', 'role', 'signup_state', 'attendance', 'service_date_local', 'minutes', 'verification_state', 'reviewed_at', 'record_id'],
                [[r['name'], view['title'], r['role_title'], r['status'], r['attendance'], (r['record'] or {}).get('service_date', ''), r['minutes'],
                  (r['record'] or {}).get('status', 'unverified'), (r['record'] or {}).get('reviewed_at', ''), (r['record'] or {}).get('id', '')] for r in view['rows']], 'localhands-event-report.csv')

    @app.post('/v1/projects/{pid}/service')
    def service_action(pid: str, body: ServiceAction, request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            rate(('service-record', user.id), 50)
            p = db.get(Project, pid)
            if not p or not (db.get(Membership, (pid, user.id)) or event_staff.can(db, p, user.id, 'roster')):
                fail('Project not found.', 404)
            action, data = body.action, body.data
            if action in {'mark_attendance', 'verify', 'correct', 'review_claim'}:
                event_staff.require(db, p, user.id, 'attendance' if action == 'mark_attendance' else 'hours')
            if is_internal_container(p.state) or p.state['demo']:
                fail('Service records are available on regular community opportunities.', 409)
            state = normalize(copy.deepcopy(p.state))
            evidence = tracking(state)
            key = user.id + ':' + body.request_key
            digest = hashlib.sha256(json.dumps([body.action, body.data], sort_keys=True).encode()).hexdigest()
            if key in evidence['requests']:
                if evidence['requests'][key] != digest:
                    fail('Use a new request key for a different action.', 409)
                return {'ok': True, 'revision': p.revision, 'replayed': True}
            if p.revision != body.revision:
                fail('This event changed. Refresh and review the latest record.', 409)
            helper = event_staff.role_for(db, p, user.id) == 'check_in'
            if helper and action == 'mark_attendance':
                instant = datetime.now(timezone.utc)
                if not datetime.fromisoformat(state['starts_at']) - timedelta(hours=1) <= instant <= datetime.fromisoformat(state['ends_at']) + timedelta(hours=6):
                    fail('Check-in access opens one hour before the event and closes six hours after it ends.', 409)
            signup_ids = data.get('signup_ids', [data.get('signup_id')])
            if action in {'mark_attendance', 'verify', 'correct'}:
                if not isinstance(signup_ids, list) or not 1 <= len(signup_ids) <= 20 or any(not isinstance(x, str) for x in signup_ids) or len(set(signup_ids)) != len(signup_ids):
                    fail('Select 1–20 distinct participants.')
                for sid in signup_ids:
                    signup = next((row for row in state['role_signups'] if row['id'] == sid), None)
                    if not signup:
                        fail('Participant not found.', 404)
                    if action == 'mark_attendance':
                        mark = data.get('mark')
                        if mark not in {'present', 'checked_out', 'no_show', 'excused'}:
                            fail('Choose a valid attendance status.')
                        if signup['status'] != 'confirmed':
                            fail('Only confirmed participants can have attendance marked. Correct verified work separately.', 409)
                        if not helper and state['starts_at'] and datetime.fromisoformat(state['starts_at']) > datetime.now(timezone.utc):
                            fail('Record attendance after the event starts.')
                        latest = next((r for r in reversed(evidence['attendance']) if r['signup_id'] == sid), None)
                        if mark == 'checked_out' and (not latest or latest['action'] != 'present'):
                            fail('Record arrival before checkout.', 409)
                        evidence['attendance'].append(dict(id=str(uuid.uuid4()), signup_id=sid, action=mark, at=stamp(), actor_id=user.id, source='host_roster'))
                        audit(state, user, mark, signup['user_id'])
                    else:
                        latest = next((r for r in reversed(evidence['attendance']) if r['signup_id'] == sid), None)
                        if action == 'verify' and latest and latest['action'] in {'no_show', 'excused'}:
                            fail('A no-show or excused participant cannot receive hours. Correct attendance first.', 409)
                        minutes = data.get('minutes_by_signup', {}).get(sid) if isinstance(data.get('minutes_by_signup'), dict) else data.get('minutes')
                        verify_time(db, p, state, user, signup, minutes, correcting=action == 'correct', reason=data.get('reason', ''), day=data.get('service_date'))
                        db.add(InboxMessage(id=str(uuid.uuid4()), recipient_id=signup['user_id'], sender_id=user.id, project_id=p.id,
                            subject='Your service time was corrected' if action == 'correct' else 'Your attendance was verified',
                            body=f"{state['title']}: your host confirmed {minutes} minutes. Your Service Passport and Community Points reflect this record.", created_at=stamp()))
            elif action in {'claim', 'edit_claim', 'withdraw_claim', 'review_claim'}:
                claim = next((r for r in evidence['claims'] if r['id'] == data.get('claim_id')), None)
                if action == 'claim':
                    if len(evidence['claims']) >= 100:
                        fail('This event has reached its service claim limit.', 409)
                    signup = next((r for r in state['role_signups'] if r['user_id'] == user.id and r['status'] == 'confirmed'), None)
                    role = next((r for r in state['roles'] if signup and r['id'] == signup['role_id']), {})
                    if not signup or p.owner_id == user.id or state.get('microtask') or role.get('delivery'):
                        fail('Submit hours for your confirmed role. Skill Missions and deliveries use their own review.', 409)
                    if any(r['user_id'] == user.id and r['status'] in {'submitted', 'needs_changes'} for r in evidence['claims']):
                        fail('Edit your existing pending claim instead.', 409)
                    claim = dict(id=str(uuid.uuid4()), user_id=user.id, name=user.name, signup_id=signup['id'], created_at=stamp())
                    evidence['claims'].append(claim)
                elif not claim:
                    fail('Claim not found.', 404)
                if action == 'review_claim':
                    if claim['user_id'] in {user.id, p.owner_id}:
                        fail('Staff cannot review their own or the event owner’s service claim.', 403)
                    if claim['status'] != 'submitted':
                        fail('This claim is no longer awaiting review.', 409)
                    decision = data.get('decision')
                    if decision not in {'approved', 'rejected', 'needs_changes'}:
                        fail('Choose approve, reject or request changes.')
                    if decision == 'approved':
                        signup = next(r for r in state['role_signups'] if r['id'] == claim['signup_id'])
                        amount = data.get('minutes', claim['minutes'])
                        if amount != claim['minutes'] and len(str(data.get('reason', '')).strip()) < 5:
                            fail('Explain the adjusted duration.')
                        verify_time(db, p, state, user, signup, amount, day=claim['service_date'], reason=data.get('reason', ''))
                    elif len(str(data.get('reason', '')).strip()) < 5:
                        fail('Explain what needs to change or why the claim was declined.')
                    claim.update(status=decision, reviewed_at=stamp(), reviewed_by=user.id, review_reason=str(data.get('reason', ''))[:500])
                    audit(state, user, 'claim_' + decision, claim['user_id'], claim['minutes'], claim.get('verified_minutes'), claim['review_reason'])
                else:
                    if claim['user_id'] != user.id:
                        fail('Claim not found.', 404)
                    if action != 'claim' and claim['status'] not in {'submitted', 'needs_changes'}:
                        fail('This claim has already been decided.', 409)
                    if action == 'withdraw_claim':
                        claim['status'] = 'withdrawn'
                    else:
                        minutes, description, day = data.get('minutes'), data.get('description'), data.get('service_date')
                        if type(minutes) is not int or not 15 <= minutes <= (240 if state.get('help_request') else 1440):
                            fail('Enter 15–1440 whole minutes, or up to 240 for a help request.')
                        if not isinstance(description, str) or not 5 <= len(description.strip()) <= 500:
                            fail('Describe the work in 5–500 characters.')
                        try:
                            parsed = date.fromisoformat(day)
                        except (ValueError, TypeError):
                            fail('Choose a valid service date.')
                        if parsed > datetime.now(ZoneInfo(state['timezone'])).date() or (state['starts_at'] and day != service_date(state, stamp())):
                            fail('Choose the event’s local service date, without future time.')
                        if state['starts_at'] and datetime.fromisoformat(state['starts_at']) > datetime.now(timezone.utc):
                            fail('Submit actual work after the event starts.')
                        claim.update(minutes=minutes, description=description.strip(), service_date=day, status='submitted', updated_at=stamp())
                    audit(state, user, action, user.id, after=claim.get('minutes'))
                if action == 'claim' or action == 'review_claim':
                    recipient = p.owner_id if action == 'claim' else claim['user_id']
                    db.add(InboxMessage(id=str(uuid.uuid4()), recipient_id=recipient, sender_id=user.id, project_id=p.id,
                        subject='Service hours awaiting review' if action == 'claim' else 'Your service hours were reviewed',
                        body=f"{state['title']}: {claim['minutes']} minutes, {claim['status'].replace('_', ' ')}. Open the event roster or My hours to review.", created_at=stamp()))
            elif action == 'dispute':
                if not isinstance(data.get('record_id'), str) or len(data['record_id']) > 100:
                    fail('Choose a valid service record.')
                record = db.get(Contribution, data.get('record_id'))
                if not record or record.user_id != user.id or record.project_id != p.id or record.source_key != source_key(p, user.id) or state.get('microtask'):
                    fail('Service record not found.', 404)
                reason = data.get('reason')
                if not isinstance(reason, str) or not 5 <= len(reason.strip()) <= 500:
                    fail('Describe the problem in 5–500 characters.')
                meta = evidence['records'].get(record.source_key, {})
                if meta.get('status') == 'disputed':
                    fail('This record is already disputed.', 409)
                lock_volunteer(db, user.id)
                audit(state, user, 'dispute', user.id, record.minutes, 0, reason)
                evidence['records'][record.source_key] = {**meta, 'status': 'disputed', 'previous_minutes': record.minutes,
                    'service_date': meta.get('service_date') or service_date(state, record.created_at), 'reviewed_at': stamp()}
                record.minutes, record.attendance = 0, 0
                db.add(InboxMessage(id=str(uuid.uuid4()), recipient_id=p.owner_id, sender_id=user.id, project_id=p.id,
                    subject='Service record needs correction', body=f"{user.name} disputed their hours for {state['title']}. Review the private audit and correct the record. Disputed time is excluded from totals.", created_at=stamp()))
            else:
                fail('Unknown service action.')
            evidence['requests'][key] = digest
            event(state, user, 'updated private attendance or service records')
            persist(db, p, state, body.revision)
            return {'ok': True, 'revision': p.revision}
