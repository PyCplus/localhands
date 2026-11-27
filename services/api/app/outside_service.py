"""Organization-reviewed service claims performed outside listed LocalHands events."""
import copy
import hashlib
import json
import re
from datetime import date, datetime, time, timedelta, timezone
from typing import Literal
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException, Request
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select

from .community_domain import CleanModel, is_internal_container, normalize
from .db import (
    Contribution,
    InboxMessage,
    Membership,
    Project,
    ResourceOrganization,
    SessionLocal,
    User,
    mission_organization_approved,
    resource_map_available,
)
from .recognition import MIN_VERIFIED_MINUTES, record_contribution
from .service_records import lock_volunteer, time_record


def _now():
    return datetime.now(timezone.utc)


def _stamp():
    return _now().isoformat()


def _normalize_title(value: str) -> str:
    return re.sub(r'\s+', ' ', value.strip().casefold())


def _parse_window(service_date: str, start_time: str, minutes: int, tz_name: str):
    try:
        tz = ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, ValueError):
        raise HTTPException(422, 'Choose a valid IANA timezone.') from None
    try:
        day = date.fromisoformat(service_date.strip())
    except (ValueError, TypeError):
        raise HTTPException(422, 'Use YYYY-MM-DD for service date.') from None
    try:
        hh, mm = map(int, start_time.strip().split(':'))
        if not (0 <= hh <= 23 and 0 <= mm <= 59):
            raise ValueError
    except Exception:
        raise HTTPException(422, 'Use HH:MM (24-hour) for start time.') from None
    local_now = datetime.now(tz)
    if day > local_now.date():
        raise HTTPException(422, 'Outside-service dates cannot be in the future.')
    start_utc = datetime.combine(day, time(hh, mm), tzinfo=tz).astimezone(timezone.utc)
    end_utc = start_utc + timedelta(minutes=minutes)
    if start_utc > _now() + timedelta(minutes=5):
        raise HTTPException(422, 'Outside-service work must have already started.')
    return day, start_utc, end_utc


class OutsideClaimInput(CleanModel):
    organization_id: UUID
    activity_title: str = Field(min_length=3, max_length=120)
    description: str = Field(min_length=10, max_length=600)
    service_date: str = Field(min_length=10, max_length=10)
    start_time: str = Field(default='09:00', min_length=5, max_length=5)
    timezone: str = Field(default='America/New_York', min_length=3, max_length=64)
    minutes: int = Field(ge=MIN_VERIFIED_MINUTES, le=720, strict=True)
    request_key: str = Field(min_length=8, max_length=100)


class OutsideResubmitInput(CleanModel):
    activity_title: str = Field(min_length=3, max_length=120)
    description: str = Field(min_length=10, max_length=600)
    service_date: str = Field(min_length=10, max_length=10)
    start_time: str = Field(default='09:00', min_length=5, max_length=5)
    timezone: str = Field(default='America/New_York', min_length=3, max_length=64)
    minutes: int = Field(ge=MIN_VERIFIED_MINUTES, le=720, strict=True)


class OutsideReviewInput(CleanModel):
    decision: Literal['verify', 'needs_changes', 'decline']
    minutes: int | None = Field(default=None, ge=MIN_VERIFIED_MINUTES, le=720)
    reason: str = Field(default='', max_length=500)
    request_key: str = Field(min_length=8, max_length=100)


class OutsideDisputeInput(CleanModel):
    reason: str = Field(min_length=5, max_length=500)


class OutsideCorrectionInput(CleanModel):
    minutes: int = Field(ge=MIN_VERIFIED_MINUTES, le=720, strict=True)
    reason: str = Field(min_length=5, max_length=500)


def find_ledger_project(db, organization_id: str, *, create: bool = False, lock: bool = False):
    query = select(Project).where(
        Project.owner_id == organization_id,
        Project.state['outside_service_ledger'].as_string().is_not(None),
    )
    if lock:
        query = query.with_for_update()
    project = db.scalar(query)
    if project or not create:
        return project
    if not mission_organization_approved(db, organization_id, lock=lock):
        raise HTTPException(409, 'Only verified organizations can review outside-service claims.')
    org = db.get(ResourceOrganization, organization_id)
    state = {
        'title': f'{org.name} outside service',
        'goal': 'Verification ledger for service performed outside listed community events.',
        'demo': False,
        'visibility': 'private',
        'outside_service_ledger': 'v1',
        'outside_claims': [],
        'outside_requests': {},
        'members': [{'id': organization_id, 'name': org.name, 'role': 'Host', 'skills': [], 'capacity': 480, 'available': True, 'opted_in': True, 'color': 0}],
        'roles': [],
        'supplies': [],
        'role_signups': [],
        'supply_pledges': [],
        'announcements': [],
        'tasks': [],
        'assignments': [],
        'declines': [],
        'activity': [],
        'created_at': _stamp(),
    }
    project = Project(
        id=str(uuid4()),
        owner_id=organization_id,
        join_code=f'outside-{uuid4().hex[:14]}',
        revision=0,
        state=state,
    )
    db.add(project)
    db.flush()
    db.add(Membership(project_id=project.id, user_id=organization_id))
    db.flush()
    return project


def _check_duplicate_and_overlap(
    db,
    user_id: str,
    organization_id: str,
    title: str,
    day: date,
    start_utc: datetime,
    end_utc: datetime,
    minutes: int,
    *,
    ignore_claim_id: str | None = None,
):
    day_iso = day.isoformat()
    norm_title = _normalize_title(title)
    day_minutes = 0
    for proj in db.scalars(select(Project).where(Project.state['outside_service_ledger'].as_string().is_not(None))).all():
        for claim in proj.state.get('outside_claims', []):
            if claim['user_id'] != user_id or claim['id'] == ignore_claim_id:
                continue
            if claim['status'] in {'declined', 'disputed'}:
                continue
            if (
                claim['organization_id'] == organization_id
                and claim['service_date'] == day_iso
                and _normalize_title(claim['activity_title']) == norm_title
            ):
                raise HTTPException(409, 'A matching outside-service claim already exists for that activity and date.')
            other_start = datetime.fromisoformat(claim['start_utc'])
            other_end = datetime.fromisoformat(claim['end_utc'])
            if start_utc < other_end and other_start < end_utc:
                raise HTTPException(409, 'This time window overlaps another outside-service claim.')
            if claim['service_date'] == day_iso:
                day_minutes += int(claim.get('verified_minutes') or claim.get('minutes') or 0)

    # Check volunteer's confirmed/attended LocalHands scheduled event windows
    member_projects = db.scalars(
        select(Project).join(Membership, Membership.project_id == Project.id).where(Membership.user_id == user_id)
    ).all()
    for p in member_projects:
        s = normalize(p.state)
        if is_internal_container(s) or s.get('demo') or not s.get('starts_at') or not s.get('ends_at'):
            continue
        if any(r['user_id'] == user_id and r['status'] in {'confirmed', 'attended'} for r in s['role_signups']):
            p_start = datetime.fromisoformat(s['starts_at'])
            p_end = datetime.fromisoformat(s['ends_at'])
            if start_utc < p_end and p_start < end_utc:
                raise HTTPException(409, f"This claim overlaps your confirmed LocalHands shift ({s['title']}).")

    # Add existing event Contributions on that same local service_date (excluding any claim-backed row if ignored)
    for contrib, other in db.execute(
        select(Contribution, Project).join(Project, Project.id == Contribution.project_id).where(
            Contribution.user_id == user_id, Contribution.minutes > 0,
        )
    ):
        if contrib.source_key.startswith('outside:'):
            continue
        if time_record(db, contrib, other)['service_date'] == day_iso:
            day_minutes += contrib.minutes

    if day_minutes + minutes > 1440:
        raise HTTPException(409, 'Total claimed and verified service on that date would exceed 24 hours.')


def volunteer_outside_claims(db, user_id: str) -> list[dict]:
    items = []
    for proj in db.scalars(select(Project).where(Project.state['outside_service_ledger'].as_string().is_not(None))).all():
        for claim in proj.state.get('outside_claims', []):
            if claim['user_id'] == user_id:
                items.append({
                    **claim,
                    'project_id': proj.id,
                    'revision': proj.revision,
                })
    items.sort(key=lambda r: r.get('submitted_at') or '', reverse=True)
    return items


def install(app, current, persist, rate):
    @app.get('/v1/outside-service/organizations')
    def list_review_orgs(request: Request):
        with SessionLocal() as db:
            current(request, db, optional=True)
            if not resource_map_available(db):
                return {'items': []}
            rows = db.scalars(
                select(ResourceOrganization).where(ResourceOrganization.verified_at.is_not(None)).order_by(ResourceOrganization.name)
            ).all()
            return {'items': [{'id': r.owner_id, 'name': r.name, 'kind': r.kind} for r in rows]}

    @app.get('/v1/outside-service/me')
    def my_outside_claims(request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            return {'items': volunteer_outside_claims(db, user.id)}

    @app.post('/v1/outside-service/claims')
    def submit_outside_claim(body: OutsideClaimInput, request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            rate(('outside-claim', user.id), 25, 3600)
            if user.email.endswith('@example.invalid'):
                raise HTTPException(403, 'Create an account to submit outside-service claims.')
            org_id = str(body.organization_id)
            if org_id == user.id:
                raise HTTPException(403, 'Reviewers cannot submit outside service to their own organization.')
            ledger = find_ledger_project(db, org_id, create=True, lock=True)
            org = db.get(ResourceOrganization, org_id)
            state = copy.deepcopy(ledger.state)
            req_key = f'{user.id}:{body.request_key}'
            req_digest = hashlib.sha256(
                json.dumps(body.model_dump(mode='json', exclude={'request_key'}), sort_keys=True).encode()
            ).hexdigest()
            existing_req = state.setdefault('outside_requests', {}).get(req_key)
            if existing_req:
                if existing_req['digest'] != req_digest:
                    raise HTTPException(409, 'Use a new request key for a different outside-service claim.')
                claim = next((c for c in state['outside_claims'] if c['id'] == existing_req['claim_id']), None)
                return {'ok': True, 'claim': claim, 'replayed': True}
            day, start_utc, end_utc = _parse_window(body.service_date, body.start_time, body.minutes, body.timezone)
            lock_volunteer(db, user.id)
            _check_duplicate_and_overlap(db, user.id, org_id, body.activity_title, day, start_utc, end_utc, body.minutes)
            stamp = _stamp()
            claim = {
                'id': str(uuid4()),
                'user_id': user.id,
                'user_name': user.name,
                'organization_id': org_id,
                'organization_name': org.name if org else 'Organization',
                'activity_title': body.activity_title.strip(),
                'description': body.description.strip(),
                'service_date': day.isoformat(),
                'start_time': body.start_time.strip(),
                'timezone': body.timezone.strip(),
                'start_utc': start_utc.isoformat(),
                'end_utc': end_utc.isoformat(),
                'minutes': body.minutes,
                'verified_minutes': None,
                'status': 'submitted',
                'receipt_status': 'verified',
                'review_reason': '',
                'contribution_id': None,
                'submitted_at': stamp,
                'reviewed_at': None,
                'reviewed_by': None,
                'corrections': 0,
            }
            state['outside_claims'].append(claim)
            state['outside_requests'][req_key] = {'digest': req_digest, 'claim_id': claim['id']}
            db.add(InboxMessage(
                id=str(uuid4()),
                recipient_id=org_id,
                sender_id=user.id,
                project_id=ledger.id,
                subject=f'Outside-service claim: {claim["activity_title"][:80]}',
                body=f'{user.name} submitted {claim["minutes"]} minutes on {claim["service_date"]}. Review under Organizer Workspace -> Outside claims.',
                created_at=stamp,
            ))
            persist(db, ledger, state, ledger.revision)
            return {'ok': True, 'claim': claim, 'replayed': False}

    def _find_claim_ledger(db, claim_id: str, *, lock: bool = False):
        query = select(Project).where(Project.state['outside_service_ledger'].as_string().is_not(None))
        if lock:
            query = query.with_for_update()
        for proj in db.scalars(query).all():
            claim = next((c for c in proj.state.get('outside_claims', []) if c['id'] == claim_id), None)
            if claim:
                return proj, claim
        return None, None

    @app.post('/v1/outside-service/claims/{claim_id}/resubmit')
    def resubmit_claim(claim_id: UUID, body: OutsideResubmitInput, request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            rate(('outside-resubmit', user.id), 25, 3600)
            ledger, claim = _find_claim_ledger(db, str(claim_id), lock=True)
            if not ledger or claim['user_id'] != user.id:
                raise HTTPException(404, 'Outside-service claim not found.')
            if claim['status'] != 'needs_changes':
                raise HTTPException(409, 'Only claims needing changes can be updated.')
            day, start_utc, end_utc = _parse_window(body.service_date, body.start_time, body.minutes, body.timezone)
            lock_volunteer(db, user.id)
            _check_duplicate_and_overlap(
                db, user.id, ledger.owner_id, body.activity_title, day, start_utc, end_utc, body.minutes,
                ignore_claim_id=str(claim_id),
            )
            state = copy.deepcopy(ledger.state)
            mut = next(c for c in state['outside_claims'] if c['id'] == str(claim_id))
            mut.update({
                'activity_title': body.activity_title.strip(),
                'description': body.description.strip(),
                'service_date': day.isoformat(),
                'start_time': body.start_time.strip(),
                'timezone': body.timezone.strip(),
                'start_utc': start_utc.isoformat(),
                'end_utc': end_utc.isoformat(),
                'minutes': body.minutes,
                'status': 'submitted',
                'submitted_at': _stamp(),
            })
            persist(db, ledger, state, ledger.revision)
            return {'ok': True, 'claim': mut}

    @app.get('/v1/organizations/me/outside-claims')
    def org_outside_claims(request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            approved = mission_organization_approved(db, user.id)
            ledger = find_ledger_project(db, user.id)
            claims = list(reversed(ledger.state.get('outside_claims', []))) if ledger else []
            return {'eligible': approved, 'items': claims}

    @app.post('/v1/outside-service/claims/{claim_id}/review')
    def review_outside_claim(claim_id: UUID, body: OutsideReviewInput, request: Request):
        cid = str(claim_id)
        with SessionLocal() as db:
            user = current(request, db)
            rate(('outside-review', user.id), 40, 3600)
            ledger, claim = _find_claim_ledger(db, cid, lock=True)
            if not ledger or ledger.owner_id != user.id:
                raise HTTPException(404, 'Outside-service claim not found.')
            if not mission_organization_approved(db, user.id, lock=True):
                raise HTTPException(409, 'Organization review is required to verify outside-service claims.')
            if claim['user_id'] == user.id:
                raise HTTPException(403, 'Reviewers cannot approve their own outside-service claim.')
            state = copy.deepcopy(ledger.state)
            mut = next(c for c in state['outside_claims'] if c['id'] == cid)
            req_key = f'review:{user.id}:{body.request_key}'
            req_digest = hashlib.sha256(
                json.dumps(body.model_dump(mode='json', exclude={'request_key'}), sort_keys=True).encode()
            ).hexdigest()
            saved = state.setdefault('outside_requests', {}).get(req_key)
            if saved:
                if saved['digest'] != req_digest:
                    raise HTTPException(409, 'Use a new request key for a different review.')
                return {'ok': True, 'status': mut['status'], 'receipt_id': mut.get('contribution_id'), 'replayed': True}
            if mut['status'] != 'submitted':
                raise HTTPException(409, 'This outside-service claim is no longer awaiting review.')

            stamp = _stamp()
            if body.decision in {'needs_changes', 'decline'}:
                if len(body.reason.strip()) < 5:
                    raise HTTPException(422, 'Explain what needs to change or why the claim was declined.')
                mut['status'] = 'needs_changes' if body.decision == 'needs_changes' else 'declined'
                mut['review_reason'] = body.reason.strip()
                mut['reviewed_at'] = stamp
                mut['reviewed_by'] = user.id
                state['outside_requests'][req_key] = {'digest': req_digest, 'claim_id': cid}
                db.add(InboxMessage(
                    id=str(uuid4()), recipient_id=mut['user_id'], sender_id=user.id, project_id=ledger.id,
                    subject='Outside-service claim updated',
                    body=f"{mut['activity_title']}: {mut['status'].replace('_', ' ')}. {mut['review_reason']}",
                    created_at=stamp,
                ))
                persist(db, ledger, state, ledger.revision)
                return {'ok': True, 'status': mut['status'], 'receipt_id': None, 'replayed': False}

            final_minutes = body.minutes if body.minutes is not None else mut['minutes']
            if final_minutes != mut['minutes'] and len(body.reason.strip()) < 5:
                raise HTTPException(422, 'Explain the adjusted duration in 5–500 characters.')
            lock_volunteer(db, mut['user_id'])
            source_key = f'outside:{cid}'
            if db.scalar(select(Contribution).where(Contribution.source_key == source_key)):
                raise HTTPException(409, 'This outside-service claim already has a verified ledger record.')
            day = date.fromisoformat(mut['service_date'])
            _check_duplicate_and_overlap(
                db, mut['user_id'], ledger.owner_id, mut['activity_title'], day,
                datetime.fromisoformat(mut['start_utc']), datetime.fromisoformat(mut['end_utc']),
                final_minutes, ignore_claim_id=cid,
            )
            contrib_id = str(uuid4())
            record_contribution(db, Contribution(
                id=contrib_id,
                source_key=source_key,
                user_id=mut['user_id'],
                project_id=ledger.id,
                recorded_by=user.id,
                minutes=final_minutes,
                points=0,
                attendance=0,
                created_at=stamp,
            ))
            mut.update({
                'status': 'verified',
                'receipt_status': 'verified',
                'verified_minutes': final_minutes,
                'contribution_id': contrib_id,
                'review_reason': body.reason.strip(),
                'reviewed_at': stamp,
                'reviewed_by': user.id,
            })
            state['outside_requests'][req_key] = {'digest': req_digest, 'claim_id': cid}
            db.add(InboxMessage(
                id=str(uuid4()), recipient_id=mut['user_id'], sender_id=user.id, project_id=ledger.id,
                subject='Outside service verified',
                body=f"{mut['activity_title']}: verified {final_minutes} minutes. View and print your receipt in My hours.",
                created_at=stamp,
            ))
            persist(db, ledger, state, ledger.revision)
            return {'ok': True, 'status': 'verified', 'receipt_id': contrib_id, 'replayed': False}

    @app.post('/v1/outside-service/claims/{claim_id}/dispute')
    def dispute_outside_claim(claim_id: UUID, body: OutsideDisputeInput, request: Request):
        cid = str(claim_id)
        with SessionLocal() as db:
            user = current(request, db)
            rate(('outside-dispute', user.id), 20, 3600)
            ledger, claim = _find_claim_ledger(db, cid, lock=True)
            if not ledger or claim['user_id'] != user.id:
                raise HTTPException(404, 'Outside-service record not found.')
            if claim.get('receipt_status') == 'disputed' or claim['status'] == 'disputed':
                raise HTTPException(409, 'This record is already disputed.')
            contrib = db.scalar(select(Contribution).where(Contribution.source_key == f'outside:{cid}'))
            if not contrib:
                raise HTTPException(404, 'Verified receipt not found.')
            lock_volunteer(db, user.id)
            contrib.minutes = 0
            state = copy.deepcopy(ledger.state)
            mut = next(c for c in state['outside_claims'] if c['id'] == cid)
            mut['status'] = 'disputed'
            mut['receipt_status'] = 'disputed'
            mut['dispute_reason'] = body.reason.strip()
            db.add(InboxMessage(
                id=str(uuid4()), recipient_id=ledger.owner_id, sender_id=user.id, project_id=ledger.id,
                subject='Outside-service record needs correction',
                body=f"{user.name} disputed outside service ({mut['activity_title']}): {body.reason.strip()}",
                created_at=_stamp(),
            ))
            persist(db, ledger, state, ledger.revision)
            return {'ok': True}

    @app.post('/v1/outside-service/claims/{claim_id}/correct')
    def correct_outside_claim(claim_id: UUID, body: OutsideCorrectionInput, request: Request):
        cid = str(claim_id)
        with SessionLocal() as db:
            user = current(request, db)
            rate(('outside-correct', user.id), 20, 3600)
            ledger, claim = _find_claim_ledger(db, cid, lock=True)
            if not ledger or ledger.owner_id != user.id:
                raise HTTPException(404, 'Outside-service record not found.')
            contrib = db.scalar(select(Contribution).where(Contribution.source_key == f'outside:{cid}'))
            if not contrib:
                raise HTTPException(404, 'Verified outside-service record not found.')
            lock_volunteer(db, claim['user_id'])
            contrib.minutes = body.minutes
            contrib.recorded_by = user.id
            state = copy.deepcopy(ledger.state)
            mut = next(c for c in state['outside_claims'] if c['id'] == cid)
            mut['verified_minutes'] = body.minutes
            mut['status'] = 'verified'
            mut['receipt_status'] = 'corrected'
            mut['corrections'] = int(mut.get('corrections', 0)) + 1
            mut['review_reason'] = body.reason.strip()
            mut['reviewed_at'] = _stamp()
            persist(db, ledger, state, ledger.revision)
            return {'ok': True}
