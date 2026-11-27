import csv
import io
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from app.main import app
from test_api import account
from test_community import action, create, details, signup


def service(client, project, operation, data, *, key=None, revision=None):
    return client.post(f"/v1/projects/{project['id']}/service", json=dict(
        revision=details(client, project)['revision'] if revision is None else revision,
        action=operation, data=data, request_key=key or str(uuid4())))


def confirmed(host, volunteer, project):
    row = signup(volunteer, project)
    assert action(host, project, 'confirm_role', {'signup_id': row['id']}).status_code == 200
    return row


def test_claim_pending_review_retry_correction_dispute_and_privacy():
    host, _ = account('Service host')
    volunteer, user = account('Service volunteer')
    outsider, _ = account('Another organizer')
    project = create(host)
    member = confirmed(host, volunteer, project)
    day = datetime.now(ZoneInfo(project['timezone'])).date().isoformat()
    claim = service(volunteer, project, 'claim', dict(minutes=90, service_date=day, description='Sorted seedlings and prepared the garden.'))
    assert claim.status_code == 200, claim.text
    assert volunteer.get('/v1/impact').json()['minutes'] == 0
    transcript = volunteer.get('/v1/me/service').json()
    assert transcript['pending_minutes'] == 90 and transcript['verified_minutes'] == 0
    pending, = transcript['claims']
    assert service(outsider, project, 'review_claim', {'claim_id': pending['id'], 'decision': 'approved'}).status_code == 404
    assert outsider.get(f"/v1/projects/{project['id']}/service").status_code == 403
    assert outsider.get(f"/v1/projects/{project['id']}/service.csv").status_code == 403
    assert 'service_tracking' not in volunteer.get(f"/v1/projects/{project['id']}").json()
    key = str(uuid4())
    revision = details(host, project)['revision']
    body = {'claim_id': pending['id'], 'decision': 'approved'}
    for _ in range(3):
        approved = service(host, project, 'review_claim', body, key=key, revision=revision)
        assert approved.status_code == 200, approved.text
    record, = volunteer.get('/v1/me/service').json()['records']
    assert record['minutes'] == 90 and record['verifier'] == 'Service host'
    assert volunteer.get('/v1/impact').json()['minutes'] == 90
    assert service(host, project, 'correct', {'signup_id': member['id'], 'minutes': 60, 'reason': 'Actual time was one hour.'}).status_code == 200
    assert volunteer.get('/v1/impact').json()['minutes'] == 60
    corrected, = volunteer.get('/v1/me/service').json()['records']
    assert corrected['id'] == record['id'] and corrected['status'] == 'corrected'
    assert corrected['corrections'] == 1
    assert service(volunteer, project, 'dispute', {'record_id': record['id'], 'reason': 'I contributed only 45 minutes.'}).status_code == 200
    impact = volunteer.get('/v1/impact').json()
    assert (impact['minutes'], impact['events'], impact['community_points']) == (0, 0, 0)
    assert not impact['badges'][0]['earned'] and not impact['awards']
    assert service(host, project, 'correct', {'signup_id': member['id'], 'minutes': 45, 'reason': 'Checked the departure record.'}).status_code == 200
    assert volunteer.get('/v1/impact').json()['minutes'] == 45
    assert len(volunteer.get('/v1/me/service').json()['records']) == 1
    assert outsider.get('/v1/me/service').json()['records'] == []
    assert user['name'] not in outsider.get('/v1/me/service.csv').text


def test_bulk_attendance_is_atomic_no_show_never_awards_and_real_minutes_required():
    host, _ = account('Roster host')
    first, _ = account('First attendee')
    second, _ = account('Second attendee')
    project = create(host, roles=[{'id': 'crew', 'title': 'Planting crew', 'description': 'Plant together.', 'slots': 2, 'minutes': 120, 'skills': []}])
    one = confirmed(host, first, project)
    two = confirmed(host, second, project)
    assert service(host, project, 'mark_attendance', {'signup_ids': [one['id'], two['id']], 'mark': 'present'}).status_code == 200
    assert first.get('/v1/impact').json()['minutes'] == 0
    invalid = service(host, project, 'verify', {'signup_ids': [one['id'], two['id']], 'minutes_by_signup': {one['id']: 60, two['id']: 0}})
    assert invalid.status_code == 422
    assert first.get('/v1/impact').json()['minutes'] == 0
    assert service(host, project, 'mark_attendance', {'signup_ids': [two['id']], 'mark': 'no_show'}).status_code == 200
    assert action(host, project, 'attendance', {'signup_id': two['id'], 'minutes': 60}).status_code == 409
    assert service(host, project, 'verify', {'signup_ids': [one['id'], two['id']], 'minutes': 60}).status_code == 409
    assert first.get('/v1/impact').json()['minutes'] == 0
    assert service(host, project, 'verify', {'signup_ids': [one['id']], 'minutes': 60}).status_code == 200
    totals = host.get(f"/v1/projects/{project['id']}/service").json()['totals']
    assert (totals['registered'], totals['attended'], totals['verified_minutes']) == (2, 1, 60)
    assert second.get('/v1/impact').json()['minutes'] == 0


def test_hour_claim_revisions_declines_and_no_privileged_edits():
    host, _ = account('Claim reviewer')
    volunteer, _ = account('Claim writer')
    other, _ = account('Other participant')
    project = create(host)
    row = confirmed(host, volunteer, project)
    other.post('/v1/join', json={'code': project['join_code']})
    day = datetime.now(ZoneInfo(project['timezone'])).date().isoformat()
    assert service(volunteer, project, 'claim', {'minutes': 90, 'service_date': day, 'description': 'Helped plant seedlings.'}).status_code == 200
    claim, = volunteer.get('/v1/me/service').json()['claims']
    assert service(other, project, 'edit_claim', {'claim_id': claim['id'], 'minutes': 99, 'service_date': day, 'description': 'Not my record.'}).status_code == 404
    assert service(volunteer, project, 'review_claim', {'claim_id': claim['id'], 'decision': 'approved'}).status_code == 403
    assert service(host, project, 'review_claim', {'claim_id': claim['id'], 'decision': 'needs_changes', 'reason': 'Please remove the lunch break.'}).status_code == 200
    assert service(volunteer, project, 'edit_claim', {'claim_id': claim['id'], 'minutes': 75, 'service_date': day, 'description': 'Planting time excluding lunch.'}).status_code == 200
    assert service(host, project, 'review_claim', {'claim_id': claim['id'], 'decision': 'rejected', 'reason': 'This was not verified.'}).status_code == 200
    assert service(volunteer, project, 'withdraw_claim', {'claim_id': claim['id']}).status_code == 409
    assert volunteer.get('/v1/impact').json()['minutes'] == 0
    assert service(host, project, 'verify', {'signup_id': row['id'], 'minutes': True}).status_code == 422


def test_concurrent_time_approvals_create_one_receipt_and_stale_writes_fail():
    host, _ = account('Concurrent reviewer')
    volunteer, _ = account('Concurrent attendee')
    project = create(host)
    row = confirmed(host, volunteer, project)
    revision = details(host, project)['revision']
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: service(host, project, 'verify', {'signup_id': row['id'], 'minutes': 75}, revision=revision), range(2)))
    assert sorted(r.status_code for r in results) == [200, 409]
    assert volunteer.get('/v1/impact').json()['minutes'] == 75
    assert len(volunteer.get('/v1/me/service').json()['records']) == 1


def test_csv_is_scoped_formula_safe_and_excludes_private_audit_notes():
    host, _ = account('CSV host')
    volunteer, _ = account('=HYPERLINK("https://example.com")')
    project = create(host, title='=SUM(1,2) Garden project')
    row = confirmed(host, volunteer, project)
    assert service(host, project, 'verify', {'signup_id': row['id'], 'minutes': 60}).status_code == 200
    assert service(host, project, 'correct', {'signup_id': row['id'], 'minutes': 45, 'reason': 'PRIVATE HOST CORRECTION NOTE'}).status_code == 200
    result = volunteer.get('/v1/me/service.csv')
    assert result.status_code == 200
    rows = list(csv.reader(io.StringIO(result.text.lstrip('\ufeff'))))
    assert rows[1][0].startswith("'=HYPERLINK") and rows[1][1].startswith("'=SUM")
    assert 'PRIVATE HOST' not in result.text
    assert 'PRIVATE HOST' not in host.get(f"/v1/projects/{project['id']}/service.csv").text
    assert TestClient(app).get('/v1/me/service.csv').status_code == 401


def test_schedule_calendar_privacy_dst_escaping_pending_and_withdrawal():
    host, _ = account('Calendar host')
    volunteer, _ = account('Calendar volunteer')
    other, _ = account('Calendar outsider')
    # On fall-back day these UTC instants span two local 1:30 AM occurrences.
    project = create(host, title='Garden, welcome; neighbors', starts_at='2027-11-07T08:30:00Z', ends_at='2027-11-07T09:30:00Z', timezone='America/Los_Angeles', location={})
    row = signup(volunteer, project)
    assert volunteer.get(f"/v1/me/schedule/{project['id']}.ics").status_code == 409
    assert other.get(f"/v1/me/schedule/{project['id']}.ics").status_code == 404
    assert action(host, project, 'confirm_role', {'signup_id': row['id']}).status_code == 200
    assert action(host, project, 'announce', {'audience': 'confirmed', 'subject': 'Private instructions', 'body': 'SECRET HOME ADDRESS 123 PRIVATE LANE'}).status_code == 200
    result = volunteer.get(f"/v1/me/schedule/{project['id']}.ics")
    assert result.status_code == 200
    assert 'DTSTART:20271107T083000Z' in result.text and 'DTEND:20271107T093000Z' in result.text
    assert 'SUMMARY:Garden\\, welcome\\; neighbors' in result.text
    assert 'PRIVATE' not in result.text and 'SECRET' not in result.text
    assert all(len(line.encode()) <= 75 for line in result.text.split('\r\n'))
    assert action(volunteer, project, 'withdraw_role', {'signup_id': row['id']}).status_code == 200
    assert volunteer.get('/v1/me/schedule').json() == []
    assert volunteer.get(f"/v1/me/schedule/{project['id']}.ics").status_code == 404


def test_mission_control_pending_does_not_mean_accepted_or_received():
    host, _ = account('Readiness host')
    volunteer, _ = account('Readiness volunteer')
    donor, _ = account('Readiness donor')
    project = create(host, roles=[{'id': 'crew', 'title': 'Planting crew', 'description': 'Plant together.', 'slots': 1, 'minutes': 60, 'skills': []}], supplies=[{'id': 'plants', 'title': 'Plants', 'description': 'Native seedlings.', 'kind': 'donate', 'quantity': 10, 'unit': 'plants'}])
    member = signup(volunteer, project)
    assert action(donor, project, 'pledge', {'supply_id': 'plants', 'quantity': 10}).status_code == 200
    view = host.get(f"/v1/projects/{project['id']}/mission-control").json()
    assert view['coverage_percent'] == 0 and view['evidence_percent'] == 0
    assert view['blocker_count'] == 2
    assert action(host, project, 'confirm_role', {'signup_id': member['id']}).status_code == 200
    assert action(host, project, 'fulfill', {'pledge_id': details(donor, project)['supply_pledges'][0]['id']}).status_code == 200
    view = host.get(f"/v1/projects/{project['id']}/mission-control").json()
    assert (view['coverage_percent'], view['evidence_percent'], view['blocker_count']) == (100, 50, 0)
    assert view['status'] == 'covered' and view['proof']['received_units'] == 10
    assert service(host, project, 'verify', {'signup_id': member['id'], 'minutes': 60}).status_code == 200
    view = host.get(f"/v1/projects/{project['id']}/mission-control").json()
    assert view['status'] == 'complete' and view['evidence_percent'] == 100


def test_mission_control_cancellation_private_plan_and_private_event_access():
    from app.db import SessionLocal, Project
    host, _ = account('Private mission host')
    volunteer, _ = account('Private mission helper')
    project = create(host, roles=[{'id': 'crew', 'title': 'Only helper', 'description': 'Help neighbors.', 'slots': 1, 'minutes': 60, 'skills': []}], supplies=[])
    row = confirmed(host, volunteer, project)
    path = f"/v1/projects/{project['id']}/mission-control"
    assert host.get(path).json()['blocker_count'] == 0
    assert action(volunteer, project, 'withdraw_role', {'signup_id': row['id']}).status_code == 200
    assert host.get(path).json()['blocker_count'] == 1
    with SessionLocal() as db:
        p = db.get(Project, project['id'])
        p.state = {**p.state, 'tasks': [{'id': 'secret', 'title': 'PRIVATE PLAN TITLE', 'deps': [], 'minutes': 30, 'skills': [], 'done': False}]}
        db.commit()
    guest = TestClient(app)
    assert 'PRIVATE PLAN TITLE' not in guest.get(path).text
    assert 'PRIVATE PLAN TITLE' in host.get(path).text
    private = create(host, visibility='private')
    assert guest.get(f"/v1/projects/{private['id']}/mission-control").status_code == 404


def test_disputed_help_removes_help_badges_and_correction_restores_same_record():
    host, _ = account('Help reviewer')
    helper, _ = account('Help participant')
    instant = datetime.now(timezone.utc)
    project = create(host, help_request=True, starts_at=(instant-timedelta(hours=1)).isoformat(), ends_at=(instant+timedelta(hours=1)).isoformat(), supplies=[], roles=[{'id': 'crew', 'title': 'Extra pair of hands', 'description': 'Sort books at the library.', 'slots': 1, 'minutes': 30, 'skills': []}])
    row = confirmed(host, helper, project)
    assert service(host, project, 'verify', {'signup_id': row['id'], 'minutes': 30}).status_code == 200
    record, = helper.get('/v1/me/service').json()['records']
    assert helper.get('/v1/impact').json()['helps'] == 1
    assert service(helper, project, 'dispute', {'record_id': record['id'], 'reason': 'The time was actually 20 minutes.'}).status_code == 200
    impact = helper.get('/v1/impact').json()
    assert (impact['helps'], impact['minutes'], impact['community_points']) == (0, 0, 0)
    assert not next(b['earned'] for b in impact['badges'] if b['id'] == 'first-help')
    assert service(host, project, 'correct', {'signup_id': row['id'], 'minutes': 20, 'reason': 'Confirmed the participant’s actual duration.'}).status_code == 200
    assert helper.get('/v1/impact').json()['helps'] == 1
    assert helper.get('/v1/me/service').json()['records'][0]['id'] == record['id']


def test_daily_time_cap_is_shared_across_hosts_and_retries_cannot_change_payload():
    host, _ = account('Daily reviewer one')
    other, _ = account('Daily reviewer two')
    volunteer, _ = account('Daily participant')
    projects = [create(host), create(other)]
    rows = []
    for owner, p in zip((host, other), projects):
        row = confirmed(owner, volunteer, p)
        current = volunteer.get(f"/v1/projects/{p['id']}").json()
        response = volunteer.post(f"/v1/projects/{p['id']}/actions", json={'revision': current['revision'], 'action': 'participation', 'data': {'capacity': 1440}})
        assert response.status_code == 200, response.text
        rows.append(row)
    key = str(uuid4())
    assert service(host, projects[0], 'verify', {'signup_id': rows[0]['id'], 'minutes': 900}, key=key).status_code == 200
    assert service(host, projects[0], 'verify', {'signup_id': rows[0]['id'], 'minutes': 901}, key=key).status_code == 409
    rejected = service(other, projects[1], 'verify', {'signup_id': rows[1]['id'], 'minutes': 600})
    assert rejected.status_code == 409 and '24 hours' in rejected.text
    assert volunteer.get('/v1/impact').json()['minutes'] == 900
