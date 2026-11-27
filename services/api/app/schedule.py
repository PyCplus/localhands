"""User-scoped schedule and portable, public-safe RFC 5545 calendar files."""
from datetime import datetime, timezone

from fastapi import HTTPException, Request
from fastapi.responses import Response
from sqlalchemy import select

from .community_domain import normalize
from .db import Membership, Project, SessionLocal


def entries(db, user):
    result = []
    for project in db.scalars(select(Project).join(Membership).where(Membership.user_id == user.id)):
        state = normalize(project.state)
        if state['demo'] or state.get('equipment_asset'):
            continue
        for job in state.get('delivery_jobs', []):
            if job.get('driver_id') == user.id and job['status'] in {'scheduled', 'in_transit'}:
                result.append(dict(id=project.id + '~' + job['id'], project_id=project.id, title='Delivery · ' + job['title'],
                    starts_at=job['pickup_start'], ends_at=job['dropoff_end'], timezone=state['timezone'], role='Donation driver',
                    status='confirmed', venue='', area='Public pickup and receiving sites · check your authorized trip details', can_cancel=True))
        if not state['starts_at'] or not state['ends_at']:
            continue
        delivery_roles = {role['id'] for role in state['roles'] if role.get('delivery')}
        own = [row for row in state['role_signups'] if row['user_id'] == user.id and row['status'] in {'requested', 'confirmed', 'attended'} and row['role_id'] not in delivery_roles]
        accepted_tasks = [row for row in state['assignments'] if row['member_id'] == user.id and row['status'] == 'accepted']
        if project.owner_id != user.id and not own and not accepted_tasks:
            continue
        roles = [role['title'] for role in state['roles'] if any(row['role_id'] == role['id'] for row in own)]
        status = 'hosting' if project.owner_id == user.id else ('confirmed' if accepted_tasks or any(row['status'] in {'confirmed', 'attended'} for row in own) else 'requested')
        result.append(dict(id=project.id, project_id=project.id, title=state['title'], starts_at=state['starts_at'], ends_at=state['ends_at'], timezone=state['timezone'],
            role=', '.join(roles) or ('Host' if status == 'hosting' else 'Task volunteer'), status=status,
            # Private meeting instructions, profiles, contacts and member names are deliberately absent.
            venue=state['location'].get('venue', ''), area=', '.join(state['location'].get(k, '') for k in ('city', 'region', 'country') if state['location'].get(k)),
            can_cancel=bool(own and any(row['status'] in {'requested', 'confirmed'} for row in own))))
    return sorted(result, key=lambda row: datetime.fromisoformat(row['starts_at']))


def escape(value):
    return str(value).replace('\\', '\\\\').replace('\r\n', '\n').replace('\r', '\n').replace('\n', '\\n').replace(';', '\\;').replace(',', '\\,')


def fold(line):
    # RFC 5545 counts octets, not Python characters. Never split a UTF-8 code point.
    lines, current = [], ''
    for char in line:
        if len((current + char).encode('utf-8')) > 75:
            lines.append(current)
            current = ' '
        current += char
    lines.append(current)
    return '\r\n'.join(lines)


def utc(value):
    return datetime.fromisoformat(value).astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')


def calendar(entry, user_id):
    lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//LocalHands//Community Schedule//EN', 'CALSCALE:GREGORIAN', 'BEGIN:VEVENT',
        f"UID:{entry['id']}-{user_id}@localhands", 'DTSTAMP:' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'),
        'DTSTART:' + utc(entry['starts_at']), 'DTEND:' + utc(entry['ends_at']), 'SUMMARY:' + escape(entry['title']),
        'DESCRIPTION:' + escape(f"{entry['role']}. Confirmed through LocalHands. Check Inbox for preparation and meeting instructions. Display timezone: {entry['timezone']}"),
        'LOCATION:' + escape(', '.join(x for x in (entry['venue'], entry['area']) if x)), 'STATUS:CONFIRMED', 'END:VEVENT', 'END:VCALENDAR']
    return '\r\n'.join(fold(line) for line in lines) + '\r\n'


def install(app, current):
    @app.get('/v1/me/schedule')
    def my_schedule(request: Request):
        with SessionLocal() as db:
            return entries(db, current(request, db))

    @app.get('/v1/me/schedule/{pid}.ics')
    def calendar_download(pid: str, request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            entry = next((row for row in entries(db, user) if row['id'] == pid), None)
            if not entry:
                raise HTTPException(404, 'Scheduled event not found.')
            if entry['status'] == 'requested':
                raise HTTPException(409, 'Wait for the host to confirm your place before adding a commitment to your calendar.')
            return Response(calendar(entry, user.id), media_type='text/calendar; charset=utf-8',
                headers={'Content-Disposition': 'attachment; filename="localhands-event.ics"'})
