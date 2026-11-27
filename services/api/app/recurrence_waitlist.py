"""M7: Bounded recurring shift series (DST-safe) and fair FIFO waitlist offers."""
import copy
from datetime import datetime, time, timedelta, timezone
from typing import Literal
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException, Request
from pydantic import Field, model_validator
from sqlalchemy import select, update

from .campaign_status import is_closed
from .community_domain import Preferences, normalize, generate_private_code
from .community_domain import CATEGORIES, CleanModel, Location, Preferences, Role, Supply, has_published_area, normalize
from .db import InboxMessage, Membership, Project, SessionLocal, User, UserProfile, public_opportunity
from .recruitment import contexts, pending_invitations
from .recruitment_engine import overlaps, role_signature


DEFAULT_OFFER_MINUTES = 60


class SeriesCreate(CleanModel):
    title: str = Field(min_length=3, max_length=100)
    goal: str = Field(min_length=20, max_length=2000)
    category: str = 'Neighborhood'
    visibility: Literal['private', 'public'] = 'public'
    timezone: str = 'America/Los_Angeles'
    first_start: datetime
    duration_minutes: int = Field(default=120, ge=15, le=1440)
    frequency: Literal['weekly', 'biweekly'] = 'weekly'
    count: int = Field(default=4, ge=2, le=12)
    location: Location = Field(default_factory=Location)
    roles: list[Role] = Field(min_length=1, max_length=20)
    supplies: list[Supply] = Field(default_factory=list, max_length=30)

    @model_validator(mode='after')
    def valid(self):
        if self.category not in CATEGORIES:
            raise ValueError('Choose a supported category.')
        if not self.first_start.tzinfo:
            raise ValueError('Provide a timezone-aware start timestamp.')
        try:
            ZoneInfo(self.timezone)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError('Choose a valid IANA timezone.')
        if len({r.id for r in self.roles}) != len(self.roles):
            raise ValueError('Role IDs must be unique.')
        if len({s.id for s in self.supplies}) != len(self.supplies):
            raise ValueError('Supply IDs must be unique.')
        return self


class SeriesEdit(CleanModel):
    scope: Literal['single', 'future_uncommitted']
    project_id: str | None = None
    title: str | None = Field(default=None, min_length=3, max_length=100)
    goal: str | None = Field(default=None, min_length=20, max_length=2000)
    duration_minutes: int | None = Field(default=None, ge=15, le=1440)
    location: Location | None = None
    from_index: int = Field(default=0, ge=0, le=11)


class WaitlistAction(CleanModel):
    action: Literal['join', 'leave', 'accept_offer', 'decline_offer', 'sweep']
    role_id: str | None = Field(default=None, max_length=100)
    offer_id: str | None = Field(default=None, max_length=64)
    offer_minutes: int = Field(default=DEFAULT_OFFER_MINUTES, ge=5, le=1440)
    availability_confirmed: bool = False


def active_waitlist_holds(state: dict, role_id: str | None = None, instant: datetime | None = None) -> int:
    """Count non-expired waitlist offers reserving open seats."""
    instant = instant or datetime.now(timezone.utc)
    wl = (state or {}).get('waitlist') or {}
    total = 0
    for rid, bucket in wl.items():
        if role_id is not None and rid != role_id:
            continue
        for entry in bucket.get('queue', []):
            if entry.get('status') == 'offered':
                exp = entry.get('expires_at')
                if not exp or datetime.fromisoformat(exp) > instant:
                    total += 1
    return total


def sweep_expired_offers(state: dict, instant: datetime) -> bool:
    changed = False
    for bucket in (state.get('waitlist') or {}).values():
        for entry in bucket.get('queue', []):
            if entry.get('status') == 'offered':
                exp = entry.get('expires_at')
                if exp and datetime.fromisoformat(exp) <= instant:
                    entry['status'] = 'expired'
                    changed = True
    return changed


def _is_eligible(db, project: Project, state: dict, role: dict, user_id: str, instant: datetime):
    row = db.get(UserProfile, user_id)
    prefs = Preferences(**(row.preferences if row else {})).model_dump()
    if not prefs['matching_available']:
        return False, 'Availability paused'
    if prefs['matching_capacity_minutes'] < role['minutes']:
        return False, 'Insufficient project capacity budget'
    if not all(sk in prefs['skills'] for sk in role.get('skills', [])):
        return False, 'Missing required role skill'
    if any(r['user_id'] == user_id and r['status'] in {'requested', 'confirmed', 'attended', 'withdrawn'} for r in state.get('role_signups', [])):
        return False, 'Already active or withdrawn here'
    sig = role_signature(state, role)
    if any(ex.get('user_id') == user_id and ex.get('role_id') == role['id'] and ex.get('signature') == sig
           for ex in state.get('recruitment_exclusions', [])):
        return False, 'Excluded by prior decline'
    if any(item.user_id == user_id for item in pending_invitations(db, project)):
        return False, 'Pending invitation active'
    if state.get('starts_at'):
        for other_id, other in contexts(db, [user_id])[user_id]:
            if other_id != project.id and overlaps(state, other):
                return False, 'Overlapping LocalHands commitment'
    return True, ''


def promote_waitlist(db, project: Project, state: dict, role: dict, instant: datetime, *, offer_minutes: int = DEFAULT_OFFER_MINUTES, actor_id: str | None = None):
    """Offer vacant places FIFO to eligible queued volunteers, respecting Shift Rescue and credentials."""
    sweep_expired_offers(state, instant)
    wl = state.setdefault('waitlist', {})
    bucket = wl.get(role['id'])
    if not bucket or not bucket.get('queue'):
        return []

    if role.get('credential') or 'First aid' in role.get('skills', []):
        bucket['handoff'] = 'manual_credential_review'
        return []
    open_rescue = any(
        inc.get('role_id') == role['id'] and inc.get('status') == 'open'
        for inc in (state.get('shift_rescue') or {}).get('incidents', [])
    )
    if open_rescue:
        bucket['handoff'] = 'shift_rescue_active'
        return []
    bucket['handoff'] = 'waitlist_active'

    confirmed = sum(r['role_id'] == role['id'] and r['status'] in {'confirmed', 'attended'} for r in state.get('role_signups', []))
    invited = sum(item.role_id == role['id'] for item in pending_invitations(db, project))
    held = active_waitlist_holds(state, role['id'], instant)
    open_places = max(0, role['slots'] - confirmed - invited - held)
    if open_places <= 0 or is_closed(state):
        return []
    if state.get('ends_at') and datetime.fromisoformat(state['ends_at']) <= instant:
        return []

    created = []
    for entry in bucket['queue']:
        if open_places <= 0:
            break
        if entry.get('status') != 'waiting':
            continue
        ok, _ = _is_eligible(db, project, state, role, entry['user_id'], instant)
        if not ok:
            continue
        expiry = instant + timedelta(minutes=offer_minutes)
        if state.get('starts_at'):
            start_dt = datetime.fromisoformat(state['starts_at'])
            if start_dt <= instant + timedelta(minutes=2):
                continue
            expiry = min(expiry, start_dt)
        entry['status'] = 'offered'
        entry['offered_at'] = instant.isoformat()
        entry['expires_at'] = expiry.isoformat()
        open_places -= 1
        created.append(entry)
        if not state.get('demo'):
            db.add(InboxMessage(
                id=str(uuid4()),
                recipient_id=entry['user_id'],
                sender_id=actor_id or project.owner_id,
                project_id=project.id,
                subject=f"Waitlist place open: {role['title']}",
                body=f"A place opened for {role['title']} at {state.get('title')}. Open the role tab to accept or decline before it expires.",
                created_at=instant.isoformat(),
            ))
    return created


def on_role_vacancy(db, project: Project, state: dict, role: dict, actor_id: str, instant: datetime):
    return promote_waitlist(db, project, state, role, instant, actor_id=actor_id)


def _has_committed_work(state: dict) -> bool:
    if any(r.get('status') in {'confirmed', 'attended'} for r in state.get('role_signups', [])):
        return True
    if any(p.get('status') in {'pledged', 'approved', 'fulfilled'} for p in state.get('supply_pledges', [])):
        return True
    return False


def _waitlist_projection(state: dict, user_id: str | None, is_organizer: bool, instant: datetime) -> dict:
    wl = state.get('waitlist') or {}
    roles_out = {}
    for role in state.get('roles', []):
        bucket = wl.get(role['id']) or {'queue': [], 'handoff': 'waitlist_active'}
        queue = bucket.get('queue', [])
        waiting = [e for e in queue if e.get('status') == 'waiting']
        offered = [e for e in queue if e.get('status') == 'offered' and (not e.get('expires_at') or datetime.fromisoformat(e['expires_at']) > instant)]
        mine = next((e for e in queue if user_id and e['user_id'] == user_id and e.get('status') in {'waiting', 'offered'}), None)
        pos = (waiting.index(mine) + 1) if (mine and mine.get('status') == 'waiting') else None
        confirmed = sum(r['role_id'] == role['id'] and r['status'] in {'confirmed', 'attended'} for r in state.get('role_signups', []))
        roles_out[role['id']] = {
            'role_id': role['id'],
            'role_title': role['title'],
            'slots': role['slots'],
            'confirmed': confirmed,
            'held_offers': len(offered),
            'waiting_count': len(waiting),
            'handoff': bucket.get('handoff', 'waitlist_active'),
            'rule': 'FIFO among eligible opted-in volunteers matching role skills with zero schedule conflicts. Offers reserve one seat for up to 60 minutes and require explicit acceptance.',
            'my_entry': {
                'id': mine['id'],
                'status': mine['status'],
                'position': pos,
                'expires_at': mine.get('expires_at'),
            } if mine else None,
            'offers': [
                {'id': e['id'], 'user_id': e['user_id'] if is_organizer else None, 'name': e['name'] if is_organizer else 'Queued neighbor', 'expires_at': e['expires_at']}
                for e in offered
            ] if (is_organizer or any(e.get('user_id') == user_id for e in offered)) else [],
        }
    return roles_out


def install(app, current):
    @app.post('/v1/series')
    def create_series(body: SeriesCreate, request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            if user.email.endswith('@example.invalid'):
                raise HTTPException(403, 'Use a full account to create recurring shifts.')
            tz = ZoneInfo(body.timezone)
            base_local = body.first_start.astimezone(tz)
            step_days = 7 if body.frequency == 'weekly' else 14
            pref_row = db.get(UserProfile, user.id)
            pref = Preferences(**(pref_row.preferences if pref_row else {})).model_dump()
            series_id = str(uuid4())
            now_iso = datetime.now(timezone.utc).isoformat()
            occ_ids = [str(uuid4()) for _ in range(body.count)]
            created = []
            for idx, pid in enumerate(occ_ids):
                target_date = base_local.date() + timedelta(days=step_days * idx)
                occ_local_start = datetime.combine(target_date, time(base_local.hour, base_local.minute), tzinfo=tz)
                occ_utc_start = occ_local_start.astimezone(timezone.utc)
                occ_utc_end = occ_utc_start + timedelta(minutes=body.duration_minutes)
                state = normalize({
                    'title': body.title,
                    'goal': body.goal,
                    'category': body.category,
                    'visibility': body.visibility,
                    'timezone': body.timezone,
                    'starts_at': occ_utc_start.isoformat(),
                    'ends_at': occ_utc_end.isoformat(),
                    'location': body.location.model_dump(mode='json'),
                    'roles': [r.model_dump(mode='json') for r in body.roles],
                    'supplies': [s.model_dump(mode='json') for s in body.supplies],
                    'demo': False,
                    'plan_status': 'draft',
                    'plan_source': 'manual',
                    'plan_version': 1,
                    'tasks': [],
                    'members': [{'id': user.id, 'name': user.name, 'role': 'Host', 'skills': pref['skills'], 'capacity': 480, 'available': True, 'opted_in': True, 'color': 0}],
                    'assignments': [],
                    'declines': [],
                    'match': None,
                    'activity': [{'id': str(uuid4()), 'actor': user.name, 'text': f'created recurring occurrence {idx + 1} of {body.count}', 'at': now_iso}],
                    'created_at': now_iso,
                    'plan_history': [],
                    'series': {
                        'series_id': series_id,
                        'index': idx,
                        'count': body.count,
                        'frequency': body.frequency,
                        'local_time': base_local.strftime('%H:%M'),
                        'duration_minutes': body.duration_minutes,
                        'occurrence_ids': occ_ids,
                    },
                })
                proj = Project(id=pid, owner_id=user.id, join_code=uuid4().hex[:14], revision=0, state=state)
                db.add(proj)
                db.flush()
                db.add(Membership(project_id=pid, user_id=user.id))
                created.append({'id': pid, 'index': idx, 'starts_at': state['starts_at'], 'ends_at': state['ends_at'], 'local_time': occ_local_start.strftime('%Y-%m-%d %H:%M %Z')})
            db.commit()
            return {'series_id': series_id, 'frequency': body.frequency, 'timezone': body.timezone, 'occurrences': created}

    @app.get('/v1/series/{series_id}')
    def get_series(series_id: str, request: Request):
        with SessionLocal() as db:
            user = current(request, db, optional=True)
            viewer_id = user.id if user else None
            rows = db.scalars(select(Project).where(Project.state['series']['series_id'].as_string() == series_id)).all()
            if not rows:
                raise HTTPException(404, 'Recurring shift series not found.')
            rows.sort(key=lambda p: (p.state.get('series') or {}).get('index', 0))
            visible = [
                {
                    'id': p.id,
                    'index': (p.state.get('series') or {}).get('index', 0),
                    'title': p.state['title'],
                    'starts_at': p.state.get('starts_at'),
                    'ends_at': p.state.get('ends_at'),
                    'timezone': p.state.get('timezone'),
                    'committed': _has_committed_work(p.state),
                    'closed': is_closed(p.state),
                }
                for p in rows
                if public_opportunity(db, p) or (viewer_id and db.get(Membership, (p.id, viewer_id)))
            ]
            if not visible:
                raise HTTPException(404, 'Recurring shift series not found.')
            first_series = rows[0].state.get('series') or {}
            return {
                'series_id': series_id,
                'frequency': first_series.get('frequency', 'weekly'),
                'timezone': rows[0].state.get('timezone'),
                'is_organizer': bool(viewer_id and rows[0].owner_id == viewer_id),
                'occurrences': visible,
            }

    @app.post('/v1/series/{series_id}/edit')
    def edit_series(series_id: str, body: SeriesEdit, request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            rows = db.scalars(select(Project).where(Project.state['series']['series_id'].as_string() == series_id)).all()
            if not rows:
                raise HTTPException(404, 'Recurring shift series not found.')
            if rows[0].owner_id != user.id:
                raise HTTPException(403, 'Only the series organizer can edit occurrences.')
            ordered_ids = sorted(p.id for p in rows)
            for pid in ordered_ids:
                db.execute(update(Project).where(Project.id == pid).values(revision=Project.revision))
            locked = [db.get(Project, pid) for pid in ordered_ids]
            locked.sort(key=lambda p: (p.state.get('series') or {}).get('index', 0))

            now_dt = datetime.now(timezone.utc)
            updated_ids = []
            skipped_committed_ids = []
            for p in locked:
                idx = (p.state.get('series') or {}).get('index', 0)
                if body.scope == 'single':
                    if p.id != body.project_id:
                        continue
                else:
                    if idx < body.from_index or (p.state.get('ends_at') and datetime.fromisoformat(p.state['ends_at']) <= now_dt):
                        continue
                    if _has_committed_work(p.state):
                        skipped_committed_ids.append(p.id)
                        continue
                if body.scope == 'single' and body.duration_minutes is not None and _has_committed_work(p.state):
                    skipped_committed_ids.append(p.id)
                    raise HTTPException(409, 'Preserve accepted volunteer commitments; only uncommitted shifts can change duration automatically.')
                state = copy.deepcopy(p.state)
                if body.title is not None:
                    state['title'] = body.title
                if body.goal is not None:
                    state['goal'] = body.goal
                if body.location is not None:
                    state['location'] = body.location.model_dump(mode='json')
                if body.duration_minutes is not None and state.get('starts_at'):
                    start_dt = datetime.fromisoformat(state['starts_at'])
                    state['ends_at'] = (start_dt + timedelta(minutes=body.duration_minutes)).isoformat()
                    state['series']['duration_minutes'] = body.duration_minutes
                p.state = state
                p.revision += 1
                updated_ids.append(p.id)
            db.commit()
            return {'series_id': series_id, 'updated_ids': updated_ids, 'skipped_committed_ids': skipped_committed_ids}

    @app.get('/v1/projects/{pid}/waitlist')
    def get_waitlist(pid: str, request: Request):
        with SessionLocal() as db:
            user = current(request, db, optional=True)
            viewer_id = user.id if user else None
            project = db.get(Project, pid)
            if not project or project.state.get('equipment_asset'):
                raise HTTPException(404, 'Community effort not found.')
            is_member = bool(viewer_id and db.get(Membership, (pid, viewer_id)))
            if not (public_opportunity(db, project) or is_member):
                raise HTTPException(404, 'Community effort not found.')
            instant = datetime.now(timezone.utc)
            return {
                'project_id': pid,
                'revision': project.revision,
                'roles': _waitlist_projection(project.state, viewer_id, bool(viewer_id == project.owner_id), instant),
            }

    @app.post('/v1/projects/{pid}/waitlist')
    def mutate_waitlist(pid: str, body: WaitlistAction, request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            db.execute(update(Project).where(Project.id == pid).values(revision=Project.revision))
            project = db.get(Project, pid)
            if not project or project.state.get('equipment_asset'):
                raise HTTPException(404, 'Community effort not found.')
            is_member = bool(db.get(Membership, (pid, user.id)))
            if not (public_opportunity(db, project) or is_member):
                raise HTTPException(404, 'Community effort not found.')
            if user.email.endswith('@example.invalid') and not project.state.get('demo'):
                raise HTTPException(403, 'Sign in to a full account to join a shift waitlist.')

            instant = datetime.now(timezone.utc)
            state = normalize(copy.deepcopy(project.state))
            sweep_expired_offers(state, instant)

            if body.action == 'sweep':
                if project.owner_id != user.id:
                    raise HTTPException(403, 'Only the organizer can sweep expired offers across roles.')
                for r in state['roles']:
                    promote_waitlist(db, project, state, r, instant, offer_minutes=body.offer_minutes, actor_id=user.id)
                project.state = state
                project.revision += 1
                db.commit()
                return {'ok': True, 'roles': _waitlist_projection(state, user.id, True, instant)}

            role = next((r for r in state['roles'] if r['id'] == body.role_id), None)
            if not role:
                raise HTTPException(404, 'Role not found.')
            wl = state.setdefault('waitlist', {})
            bucket = wl.setdefault(role['id'], {'queue': [], 'handoff': 'waitlist_active'})

            if body.action == 'join':
                if is_closed(state) or (state.get('ends_at') and datetime.fromisoformat(state['ends_at']) <= instant):
                    raise HTTPException(409, 'This effort is closed to waitlist signups.')
                if project.owner_id == user.id and not state.get('demo'):
                    raise HTTPException(403, 'Hosts manage roles rather than joining their own waitlist.')
                if any(e['user_id'] == user.id and e['status'] in {'waiting', 'offered'} for e in bucket['queue']):
                    raise HTTPException(409, 'You are already in the waitlist queue for this role.')
                ok, reason = _is_eligible(db, project, state, role, user.id, instant)
                if not ok:
                    raise HTTPException(409, f'Not eligible for waitlist right now: {reason}.')
                entry = {
                    'id': str(uuid4()),
                    'user_id': user.id,
                    'name': user.name,
                    'joined_at': instant.isoformat(),
                    'status': 'waiting',
                    'offered_at': None,
                    'expires_at': None,
                }
                bucket['queue'].append(entry)
                if not db.get(Membership, (pid, user.id)):
                    pref_row = db.get(UserProfile, user.id)
                    pref = Preferences(**(pref_row.preferences if pref_row else {})).model_dump()
                    db.add(Membership(project_id=pid, user_id=user.id))
                    state['members'].append({'id': user.id, 'name': user.name, 'role': 'Volunteer', 'skills': pref['skills'], 'capacity': pref['matching_capacity_minutes'], 'available': True, 'opted_in': True, 'color': len(state['members']) % 7})
            elif body.action == 'leave':
                target = next((e for e in bucket['queue'] if e['user_id'] == user.id and e['status'] in {'waiting', 'offered'}), None)
                if not target:
                    raise HTTPException(404, 'No active waitlist entry found.')
                target['status'] = 'withdrawn'
                promote_waitlist(db, project, state, role, instant, offer_minutes=body.offer_minutes, actor_id=user.id)
            elif body.action in {'accept_offer', 'decline_offer'}:
                target = next((e for e in bucket['queue'] if e['id'] == body.offer_id), None)
                if not target:
                    raise HTTPException(404, 'Waitlist offer not found.')
                if target['user_id'] != user.id:
                    raise HTTPException(403, 'Only the offered volunteer can respond to this offer.')
                if target['status'] != 'offered':
                    raise HTTPException(409, 'This waitlist offer is no longer active.')
                if body.action == 'accept_offer':
                    if state.get('starts_at') and not body.availability_confirmed:
                        raise HTTPException(422, 'Confirm that you can attend at the scheduled time.')
                    if target.get('expires_at') and datetime.fromisoformat(target['expires_at']) <= instant:
                        target['status'] = 'expired'
                        promote_waitlist(db, project, state, role, instant, offer_minutes=body.offer_minutes, actor_id=user.id)
                        project.state = state
                        project.revision += 1
                        db.commit()
                        raise HTTPException(409, 'This waitlist offer expired and passed to the next volunteer.')
                    # Temporarily mark pending->accept check so held count excludes self
                    target['status'] = 'accepting'
                    ok, reason = _is_eligible(db, project, state, role, user.id, instant)
                    if not ok:
                        target['status'] = 'declined'
                        promote_waitlist(db, project, state, role, instant, offer_minutes=body.offer_minutes, actor_id=user.id)
                        project.state = state
                        project.revision += 1
                        db.commit()
                        raise HTTPException(409, f'Unable to accept waitlist place: {reason}.')
                    confirmed = sum(r['role_id'] == role['id'] and r['status'] in {'confirmed', 'attended'} for r in state['role_signups'])
                    invited = sum(item.role_id == role['id'] for item in pending_invitations(db, project))
                    other_held = active_waitlist_holds(state, role['id'], instant)
                    if confirmed + invited + other_held >= role['slots']:
                        target['status'] = 'waiting'
                        raise HTTPException(409, 'All role places are now filled.')
                    target['status'] = 'accepted'
                    state['role_signups'].append({
                        'id': str(uuid4()),
                        'user_id': user.id,
                        'name': user.name,
                        'role_id': role['id'],
                        'status': 'confirmed',
                        'created_at': instant.isoformat(),
                        'role_signature': role_signature(state, role),
                        'private_code': generate_private_code(),
                    })
                    if not state.get('demo'):
                        db.add(InboxMessage(
                            id=str(uuid4()),
                            recipient_id=project.owner_id,
                            sender_id=user.id,
                            project_id=project.id,
                            subject=f"Waitlist volunteer confirmed: {role['title']}",
                            body=f"{user.name} accepted an open waitlist place for {role['title']}.",
                            created_at=instant.isoformat(),
                        ))
                else:
                    target['status'] = 'declined'
                    state.setdefault('recruitment_exclusions', []).append({
                        'user_id': user.id,
                        'role_id': role['id'],
                        'signature': role_signature(state, role),
                    })
                    promote_waitlist(db, project, state, role, instant, offer_minutes=body.offer_minutes, actor_id=user.id)

            project.state = state
            project.revision += 1
            db.commit()
            return {'ok': True, 'revision': project.revision, 'roles': _waitlist_projection(state, user.id, project.owner_id == user.id, instant)}

    return create_series, mutate_waitlist
