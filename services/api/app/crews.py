"""Private event crews. Group planning never makes an individual commitment."""
import copy
import hashlib
import json
from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select

from .campaign_status import is_closed
from .db import Friendship, InboxMessage, Project, SessionLocal, User, mission_organization_approved, public_opportunity

INVITE_SUBJECT = 'You’re invited to a volunteer crew'
WINDOWS = ('first', 'middle', 'last')


class CrewAction(BaseModel):
    revision: int = Field(ge=0)
    action: Literal['create', 'invite', 'accept', 'decline', 'windows', 'leave', 'cancel_invite', 'close']
    crew_id: str | None = Field(default=None, max_length=100)
    name: str = Field(default='', max_length=60)
    user_id: str | None = Field(default=None, max_length=100)
    windows: list[Literal['first', 'middle', 'last']] = Field(default_factory=list, max_length=3)
    consent: bool = False
    request_key: str = Field(min_length=8, max_length=100)


def fail(message, status=409):
    raise HTTPException(status, message)


def relation(db, a, b):
    return db.get(Friendship, tuple(sorted((a, b))))


def friends(db, a, b):
    row = relation(db, a, b)
    return bool(row and row.status == 'accepted' and not row.blocked_by)


def blocked(db, a, b):
    row = relation(db, a, b)
    return bool(row and row.blocked_by)


def supported(db, project):
    state = project.state
    return bool(not state['demo'] and public_opportunity(db, project) and state.get('starts_at') and state.get('ends_at') and
        state.get('location', {}).get('venue') and not state.get('microtask') and not state.get('help_request') and
        not state.get('equipment_asset') and mission_organization_approved(db, project.owner_id))


def open_for_planning(db, project):
    return supported(db, project) and not is_closed(project.state) and datetime.fromisoformat(project.state['ends_at']) > datetime.now(timezone.utc)


def active_crew(state, user_id, *, exclude=None):
    return next((crew for crew in state.get('event_crews', {}).get('crews', []) if crew['status'] == 'open' and crew['id'] != exclude and
        any(member['user_id'] == user_id and member['status'] == 'accepted' for member in crew['members'])), None)


def window_choices(state):
    if not state.get('starts_at') or not state.get('ends_at'):
        return []
    start, end = datetime.fromisoformat(state['starts_at']), datetime.fromisoformat(state['ends_at'])
    return [dict(id=key, starts_at=(start + (end-start)*index/3).isoformat(),
        ends_at=(start + (end-start)*(index+1)/3).isoformat()) for index, key in enumerate(WINDOWS)]


def projection(db, project, viewer):
    state = project.state
    owner = viewer.id == project.owner_id
    results = []
    for crew in state.get('event_crews', {}).get('crews', []):
        own = next((m for m in crew['members'] if m['user_id'] == viewer.id), None)
        if not owner and (not own or own['status'] not in {'accepted', 'invited'}):
            continue
        if own and own['status'] == 'invited' and not friends(db, crew['creator_id'], viewer.id):
            continue
        accepted = [m for m in crew['members'] if m['status'] == 'accepted']
        shared = owner or own['status'] == 'accepted'
        restricted = any(blocked(db, viewer.id, m['user_id']) for m in accepted if m['user_id'] != viewer.id)
        visible = accepted if shared else [own]
        if own and own['user_id'] == crew['creator_id']:
            visible = crew['members']
        people = []
        for member in visible:
            if member['user_id'] != viewer.id and not owner and blocked(db, viewer.id, member['user_id']):
                continue
            signup = next((s for s in reversed(state.get('role_signups', [])) if s['user_id'] == member['user_id']), None)
            role = next((r for r in state['roles'] if signup and r['id'] == signup['role_id']), None)
            people.append(dict(user_id=member['user_id'], name=db.get(User, member['user_id']).name, status=member['status'],
                windows=member.get('windows', []) if shared else [], signup_status=signup['status'] if signup and shared else None,
                role=role['title'] if role and shared else None))
        common = set(WINDOWS)
        if len(accepted) < 2 or restricted or not shared:
            common.clear()
        else:
            for member in accepted:
                common.intersection_update(member.get('windows', []))
        creator_hidden = not owner and blocked(db, viewer.id, crew['creator_id'])
        results.append(dict(id=crew['id'], name=crew['name'], status=crew['status'], creator_id=None if creator_hidden else crew['creator_id'],
            creator_name='Connection unavailable' if creator_hidden else db.get(User, crew['creator_id']).name, mine=bool(own and own['status'] == 'accepted'),
            invited=bool(own and own['status'] == 'invited'), members=people,
            accepted_count=len(accepted) if shared else None, common_windows=[w for w in WINDOWS if w in common], privacy_limited=restricted))
    friend_rows = db.scalars(select(Friendship).where(
        (Friendship.low_id == viewer.id) | (Friendship.high_id == viewer.id), Friendship.status == 'accepted'))
    contacts = []
    for row in friend_rows:
        other = row.high_id if row.low_id == viewer.id else row.low_id
        if not row.blocked_by and other != project.owner_id:
            person = db.get(User, other)
            if person and not person.email.endswith('@example.invalid'):
                contacts.append(dict(id=person.id, name=person.name))
    return dict(id=project.id, revision=project.revision, supported=supported(db, project), accepting=open_for_planning(db, project),
        is_host=owner, crews=results, friends=contacts, windows=window_choices(state), timezone=state['timezone'],
        explanation='Crew planning is available for dated public-venue events hosted by a reviewed organization. Each person applies for a role independently. Joining a crew reserves no volunteer place.')


def install(app, current, persist, event, rate):
    def access(db, pid, viewer):
        project = db.get(Project, pid)
        if not project or not public_opportunity(db, project) or project.state.get('equipment_asset'):
            fail('Published community event not found.', 404)
        return project

    @app.get('/v1/me/crew-invitations')
    def invitations(request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            projects = db.scalars(select(Project).join(InboxMessage, InboxMessage.project_id == Project.id).where(
                InboxMessage.recipient_id == user.id, InboxMessage.subject == INVITE_SUBJECT).order_by(InboxMessage.created_at.desc()).limit(100)).unique()
            items = []
            for project in projects:
                if not open_for_planning(db, project):
                    continue
                for crew in project.state.get('event_crews', {}).get('crews', []):
                    if crew['status'] == 'open' and friends(db, crew['creator_id'], user.id) and any(m['user_id'] == user.id and m['status'] == 'invited' for m in crew['members']):
                        items.append(dict(id=crew['id'], project_id=project.id, title=project.state['title'], name=crew['name'],
                            inviter=db.get(User, crew['creator_id']).name))
            return items

    @app.get('/v1/projects/{pid}/crews')
    def read(pid: str, request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            return projection(db, access(db, pid, user), user)

    @app.post('/v1/projects/{pid}/crews')
    def act(pid: str, body: CrewAction, request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            rate(('crew-actions', user.id), 30)
            p = access(db, pid, user)
            if user.email.endswith('@example.invalid'):
                fail('Use a full account for event crews.', 403)
            state = copy.deepcopy(p.state)
            record = state.setdefault('event_crews', {'crews': [], 'requests': {}})
            key = user.id + ':' + body.request_key
            digest = hashlib.sha256(json.dumps(body.model_dump(exclude={'revision', 'request_key'}), sort_keys=True).encode()).hexdigest()
            if key in record['requests']:
                if record['requests'][key] != digest:
                    fail('Use a new request key for a different crew action.')
                return {'ok': True, 'revision': p.revision, 'replayed': True}
            if p.revision != body.revision:
                fail('The event or crew changed. Refresh and try again.')
            if not supported(db, p):
                fail('Use a dated public-venue event from a reviewed organization for crew planning.')
            if body.action not in {'leave', 'decline', 'cancel_invite', 'close'} and not open_for_planning(db, p):
                fail('This event is closed to new crew planning.')
            at = datetime.now(timezone.utc).isoformat()
            crew = next((c for c in record['crews'] if c['id'] == body.crew_id), None)
            if body.action == 'create':
                if p.owner_id == user.id:
                    fail('The event host reviews crews; volunteers create their own crews.', 403)
                if not 2 <= len(body.name.strip()) <= 60 or not body.consent:
                    fail('Name your crew and agree to share your event participation with the crew and host.', 422)
                if active_crew(state, user.id):
                    fail('You already belong to a crew for this event.')
                if sum(c['status'] == 'open' for c in record['crews']) >= 4 or len(record['crews']) >= 20:
                    fail('This event has reached its crew limit.')
                crew = dict(id=str(uuid4()), name=body.name.strip(), creator_id=user.id, status='open', created_at=at,
                    members=[dict(user_id=user.id, status='accepted', windows=[], at=at)], audit=[])
                record['crews'].append(crew)
            else:
                if not crew:
                    fail('Crew not found.', 404)
                own = next((m for m in crew['members'] if m['user_id'] == user.id), None)
                creator = crew['creator_id'] == user.id
                if not own or own['status'] not in {'accepted', 'invited'}:
                    fail('Crew not found.', 404)
                if crew['status'] != 'open' and body.action != 'leave':
                    fail('This crew is closed.')
                if body.action in {'invite', 'cancel_invite', 'close'} and not creator:
                    fail('Only the crew creator can manage invitations or close the crew.', 403)
                if body.action == 'invite':
                    recipient = db.get(User, body.user_id) if body.user_id else None
                    if not recipient or not friends(db, user.id, recipient.id) or recipient.id == p.owner_id:
                        fail('Choose an accepted, unblocked friend who is not the event host.', 403)
                    if any(m['user_id'] == recipient.id for m in crew['members']):
                        fail('This person already has a response or invitation in this crew.')
                    if len(crew['members']) >= 10:
                        fail('A crew can contact at most nine friends for this event.')
                    crew['members'].append(dict(user_id=recipient.id, status='invited', windows=[], at=at))
                    db.add(InboxMessage(id=str(uuid4()), recipient_id=recipient.id, sender_id=user.id, project_id=p.id, subject=INVITE_SUBJECT,
                        body=f"{user.name} invited you to {crew['name']} at {state['title']}. Open Your crew on the event to choose whether to join. This invitation reserves no volunteer place.", created_at=at))
                elif body.action in {'accept', 'decline'}:
                    if own['status'] != 'invited':
                        fail('Only the invited person can answer their pending invitation.')
                    if body.action == 'accept':
                        if not body.consent or not friends(db, crew['creator_id'], user.id):
                            fail('Confirm sharing with the crew and retain an accepted friendship with the inviter.', 403)
                        if any(blocked(db, user.id, m['user_id']) for m in crew['members'] if m['status'] == 'accepted'):
                            fail('This crew cannot be joined with the current connection privacy settings.', 403)
                        if active_crew(state, user.id, exclude=crew['id']):
                            fail('You already belong to another crew for this event.')
                        if sum(m['status'] == 'accepted' for m in crew['members']) >= 5:
                            fail('This crew already has five people. You can still apply for an event role independently.')
                    own.update(status='accepted' if body.action == 'accept' else 'declined', at=at)
                elif body.action == 'windows':
                    if own['status'] != 'accepted' or len(set(body.windows)) != len(body.windows):
                        fail('Choose distinct event windows for your own accepted crew membership.', 422)
                    own['windows'] = body.windows
                elif body.action == 'leave':
                    if creator and crew['status'] == 'open':
                        fail('Close your crew first. Existing role signups remain unchanged.')
                    if own['status'] != 'accepted':
                        fail('Decline a pending invitation instead.')
                    own.update(status='left', windows=[], at=at)
                elif body.action == 'cancel_invite':
                    target = next((m for m in crew['members'] if m['user_id'] == body.user_id and m['status'] == 'invited'), None)
                    if not target:
                        fail('Pending crew invitation not found.', 404)
                    target.update(status='revoked', at=at)
                elif body.action == 'close':
                    crew['status'] = 'closed'
                    for member in crew['members']:
                        member['windows'] = []
                        if member['status'] == 'invited':
                            member['status'] = 'revoked'
            crew['audit'].append(dict(action=body.action, actor_id=user.id, at=at))
            record['requests'][key] = digest
            # Avoid publishing names, availability, group membership or invitation outcomes in the shared activity stream.
            persist(db, p, state, body.revision)
            return {'ok': True, 'revision': p.revision, 'crew_id': crew['id']}

    return act
