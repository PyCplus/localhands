"""Explicit, recipient-approved staff capabilities for one assigned event."""
import copy
import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select

from .db import Friendship, InboxMessage, Membership, Project, SessionLocal, User, mission_organization_approved

SUBJECT = 'You’re invited to help host an event'
SCOPES = {
    'owner': {'roster', 'attendance', 'hours', 'export', 'announce', 'confirm'},
    'coordinator': {'roster', 'attendance', 'hours', 'export', 'announce', 'confirm'},
    'check_in': {'roster', 'attendance'},
}


def supported(db, project):
    s = project.state
    return bool(not s['demo'] and s.get('starts_at') and s.get('ends_at') and s.get('location', {}).get('venue') and
        not s.get('help_request') and not s.get('microtask') and not s.get('equipment_asset') and mission_organization_approved(db, project.owner_id))


def effective_status(row):
    return 'expired' if row['status'] == 'invited' and datetime.fromisoformat(row['expires_at']) <= datetime.now(timezone.utc) else row['status']


def role_for(db, project, user_id):
    if project.owner_id == user_id:
        return 'owner'
    if not supported(db, project):
        return None
    return next((r['role'] for r in project.state.get('event_staff', {}).get('invitations', []) if r['user_id'] == user_id and r['status'] == 'accepted'), None)


def can(db, project, user_id, scope):
    return scope in SCOPES.get(role_for(db, project, user_id), set())


def require(db, project, user_id, scope):
    if not can(db, project, user_id, scope):
        raise HTTPException(403, 'Your access does not include this action for this event.')


def capabilities(db, project, user_id):
    role = role_for(db, project, user_id)
    return {'role': role, **{name: name in SCOPES.get(role, set()) for name in SCOPES['owner']}}


def eligible_ids(db, project):
    members = set(db.scalars(select(Membership.user_id).where(Membership.project_id == project.id)))
    friends = db.scalars(select(Friendship).where((Friendship.low_id == project.owner_id) | (Friendship.high_id == project.owner_id), Friendship.status == 'accepted'))
    members.update(row.high_id if row.low_id == project.owner_id else row.low_id for row in friends if not row.blocked_by)
    members.discard(project.owner_id)
    return members


class StaffAction(BaseModel):
    revision: int = Field(ge=0)
    action: Literal['invite', 'accept', 'decline', 'revoke']
    invitation_id: str | None = Field(default=None, max_length=100)
    user_id: str | None = Field(default=None, max_length=100)
    role: Literal['coordinator', 'check_in'] | None = None
    consent: bool = False
    request_key: str = Field(min_length=8, max_length=100)


def install(app, current, persist, rate):
    @app.get('/v1/projects/{pid}/staff')
    def staff(pid: str, request: Request):
        with SessionLocal() as db:
            user = current(request, db); p = db.get(Project, pid)
            if not p or p.owner_id != user.id:
                raise HTTPException(404, 'Your hosted event was not found.')
            ids = eligible_ids(db, p)
            contacts = [dict(id=u.id, name=u.name) for u in db.scalars(select(User).where(User.id.in_(ids))) if not u.email.endswith('@example.invalid')]
            invites = [{**{key: row[key] for key in ('id', 'user_id', 'role', 'created_at', 'expires_at')},
                        'status': effective_status(row), 'name': db.get(User, row['user_id']).name} for row in p.state.get('event_staff', {}).get('invitations', [])]
            return dict(id=p.id, revision=p.revision, supported=supported(db, p), invitations=invites, contacts=contacts)

    @app.get('/v1/me/event-staff')
    def assignments(request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            projects = db.scalars(select(Project).join(InboxMessage, InboxMessage.project_id == Project.id).where(
                InboxMessage.recipient_id == user.id, InboxMessage.subject == SUBJECT).order_by(InboxMessage.created_at.desc()).limit(200)).unique()
            items = []
            for p in projects:
                for row in p.state.get('event_staff', {}).get('invitations', []):
                    if row['user_id'] == user.id and effective_status(row) in {'invited', 'accepted'}:
                        items.append(dict(id=row['id'], project_id=p.id, title=p.state['title'], revision=p.revision, role=row['role'],
                            status=effective_status(row), host=db.get(User, p.owner_id).name, starts_at=p.state['starts_at'],
                            timezone=p.state['timezone'], expires_at=row['expires_at']))
            return items

    @app.get('/v1/projects/{pid}/staff-workspace')
    def workspace(pid: str, request: Request):
        with SessionLocal() as db:
            user = current(request, db); p = db.get(Project, pid)
            if not p:
                raise HTTPException(404, 'Event not found.')
            require(db, p, user.id, 'roster')
            s = p.state
            return dict(id=p.id, revision=p.revision, title=s['title'], starts_at=s['starts_at'], ends_at=s['ends_at'], timezone=s['timezone'],
                venue=s.get('location', {}).get('venue', ''), host=db.get(User, p.owner_id).name,
                roles=[{k: r[k] for k in ('id', 'title')} for r in s['roles']], capabilities=capabilities(db, p, user.id))

    @app.post('/v1/projects/{pid}/staff')
    def staff_action(pid: str, body: StaffAction, request: Request):
        with SessionLocal() as db:
            user = current(request, db); p = db.get(Project, pid)
            if not p:
                raise HTTPException(404, 'Event not found.')
            rate(('event-staff', user.id), 30)
            owner = p.owner_id == user.id
            if body.action in {'invite', 'revoke'} and not owner:
                raise HTTPException(403, 'Only the event owner manages staff access.')
            s = copy.deepcopy(p.state)
            state = s.setdefault('event_staff', {'invitations': [], 'audit': [], 'requests': {}})
            invitation = next((r for r in state['invitations'] if r['id'] == body.invitation_id), None)
            if body.action in {'accept', 'decline'} and (not invitation or invitation['user_id'] != user.id):
                raise HTTPException(404, 'Your staff invitation was not found.')
            key = user.id + ':' + body.request_key
            digest = hashlib.sha256(json.dumps(body.model_dump(exclude={'revision', 'request_key'}), sort_keys=True).encode()).hexdigest()
            if key in state['requests']:
                if state['requests'][key] != digest:
                    raise HTTPException(409, 'Use a new request key for a different staff action.')
                return {'ok': True, 'revision': p.revision, 'replayed': True}
            if p.revision != body.revision:
                raise HTTPException(409, 'This event changed. Refresh before changing access.')
            at = datetime.now(timezone.utc)
            if body.action == 'invite':
                if not supported(db, p):
                    raise HTTPException(409, 'Delegate staff access on a reviewed organization’s dated public-venue event.')
                recipient = db.get(User, body.user_id) if body.user_id else None
                if not recipient or recipient.id not in eligible_ids(db, p) or recipient.email.endswith('@example.invalid') or not body.role:
                    raise HTTPException(403, 'Choose a current participant or accepted friend and a specific staff role.')
                active = [r for r in state['invitations'] if effective_status(r) in {'invited', 'accepted'}]
                if any(r['user_id'] == recipient.id for r in active):
                    raise HTTPException(409, 'Revoke the existing offer or access before sending a different role.')
                if len(active) >= 6 or len(state['invitations']) >= 100:
                    raise HTTPException(409, 'This event has reached its staff invitation limit.')
                invitation = dict(id=str(uuid4()), user_id=recipient.id, role=body.role, status='invited',
                    created_at=at.isoformat(), expires_at=(at+timedelta(days=7)).isoformat())
                state['invitations'].append(invitation)
                db.add(InboxMessage(id=str(uuid4()), recipient_id=recipient.id, sender_id=user.id, project_id=p.id, subject=SUBJECT,
                    body=f"{user.name} invited you as {body.role.replace('_', ' ')} for {s['title']}. Review the event-specific permissions in My community before accepting. Access lasts until the owner revokes it.", created_at=at.isoformat()))
            elif body.action in {'accept', 'decline'}:
                if effective_status(invitation) != 'invited':
                    raise HTTPException(409, 'This staff invitation is no longer pending.')
                if body.action == 'accept' and (not body.consent or not supported(db, p) or user.id not in eligible_ids(db, p)):
                    raise HTTPException(403, 'Review and explicitly accept the current event-specific permissions.')
                invitation.update(status='accepted' if body.action == 'accept' else 'declined', responded_at=at.isoformat())
            else:
                if not invitation or effective_status(invitation) not in {'invited', 'accepted'}:
                    raise HTTPException(409, 'This staff offer or access is no longer active.')
                invitation.update(status='revoked', revoked_at=at.isoformat())
                db.add(InboxMessage(id=str(uuid4()), recipient_id=invitation['user_id'], sender_id=user.id, project_id=p.id,
                    subject='Your event staff access ended', body=f"The owner ended your staff offer or access for {s['title']}. Your volunteer commitments are unchanged.", created_at=at.isoformat()))
            state['audit'].append(dict(invitation_id=invitation['id'], actor_id=user.id, action=body.action, at=at.isoformat()))
            state['requests'][key] = digest
            persist(db, p, s, body.revision)
            return {'ok': True, 'revision': p.revision, 'invitation_id': invitation['id']}

    return staff_action
