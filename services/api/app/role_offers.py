"""Deadlines stored with the role holds in the revisioned project document."""
from datetime import datetime, timedelta, timezone


def response_deadline(state, now, response_minutes=None):
    if response_minutes is None:
        response_minutes = 48 * 60
    if type(response_minutes) is not int or not 5 <= response_minutes <= 7 * 24 * 60:
        raise ValueError('Choose a response window of five minutes to seven days.')
    deadline = now + timedelta(minutes=response_minutes)
    start = state.get('starts_at')
    if start and datetime.fromisoformat(start) > now:
        deadline = min(deadline, datetime.fromisoformat(start))
    for limit in (state.get('ends_at'), (state.get('microtask') or {}).get('due_at')):
        if limit:
            deadline = min(deadline, datetime.fromisoformat(limit))
    if deadline < now + timedelta(minutes=5):
        raise ValueError('There is less than five minutes to respond before this work starts or closes.')
    return deadline.astimezone(timezone.utc).isoformat()


def invitation_deadlines(state):
    return {hold['id']:hold['expires_at'] for hold in state.get('role_invite_reservations', [])
            if hold.get('expires_at')}


def expired(deadline, now):
    return bool(deadline and datetime.fromisoformat(deadline) <= now)
