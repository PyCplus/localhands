"""Tests for streamlined operational milestones: pending applications, role checklists, onsite check-in codes, org reports CSV, withdrawal notes, and no-show follow-up."""
import copy
import csv
import io
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from app.db import Project, SessionLocal
from app.main import app, limits
from test_resource_map import approved


def make_user(name, email, skills=None, city='Claremont'):
    client = TestClient(app)
    res = client.post('/v1/auth/register', json={
        'name': name,
        'email': email,
        'password': 'ops-password-2026',
        'confirmation_password': 'ops-password-2026',
    })
    assert res.status_code == 200, res.text
    prof = client.get('/v1/profile').json()
    prof.update(
        city=city,
        region='California',
        country='United States',
        skills=skills if skills is not None else ['Coordination', 'Logistics'],
        matching_opt_in=True,
        matching_available=True,
        matching_capacity_minutes=600,
        onboarding_completed=True,
        onboarding_step=3,
    )
    assert client.post('/v1/profile', json=prof).status_code == 200
    return client, res.json()['id']


def post_community(client, pid, action, data):
    current = client.get(f'/v1/projects/{pid}/community').json()
    return client.post(
        f'/v1/projects/{pid}/community',
        json={'revision': current['revision'], 'action': action, 'data': data},
    )


def test_role_checklist_privacy_and_my_applications():
    limits.clear()
    tag = uuid4().hex[:8]
    town = f'Town-{tag}'
    host, _ = make_user('Ops Host', f'ops-host-{tag}@ops.test', city=town)
    vol_req, _ = make_user('Ops Vol', f'ops-vol-{tag}@ops.test', city=town)
    vol_wait, _ = make_user('Ops Wait', f'ops-wait-{tag}@ops.test', city=town)
    vol_inv, vol_inv_id = make_user('Ops Inv', f'ops-inv-{tag}@ops.test', skills=['First aid', 'Logistics'], city=town)
    outsider, _ = make_user('Ops Out', f'ops-out-{tag}@ops.test', city=town)

    start = datetime.now(timezone.utc) + timedelta(days=2)
    end = start + timedelta(hours=3)
    ev = host.post('/v1/community', json={
        'title': 'Trailhead Signage Workday',
        'goal': 'Install weatherproof park directional markers along the lower trail loop.',
        'category': 'Environment',
        'visibility': 'public',
        'starts_at': start.isoformat(),
        'ends_at': end.isoformat(),
        'timezone': 'America/Los_Angeles',
        'location': {'venue': 'Sycamore Canyon', 'city': town, 'region': 'California', 'country': 'United States'},
        'roles': [
            {
                'id': 'prep',
                'title': 'Marker Installer',
                'description': 'Mount wooden posts along trail.',
                'slots': 1,
                'minutes': 90,
                'skills': [],
                'checklist': ['Bring work gloves', 'bring work gloves', '  Arrive 10m early  '],
            },
            {
                'id': 'coord',
                'title': 'Supply Runner',
                'description': 'Deliver water jugs to trail stations.',
                'slots': 1,
                'minutes': 60,
                'skills': ['First aid'],
                'checklist': ['Check cooler latch'],
            },
        ],
        'supplies': [{'id': 'stakes', 'title': 'Wooden stakes', 'description': 'Sturdy wood stakes.', 'kind': 'donate', 'quantity': 12, 'unit': 'stakes'}],
    })
    assert ev.status_code == 200, ev.text
    pid = ev.json()['id']

    # Organizer sees deduplicated checklist on detail
    host_detail = host.get(f'/v1/projects/{pid}/community').json()
    assert host_detail['roles'][0]['checklist'] == ['Bring work gloves', 'Arrive 10m early']

    # Outsider & public discover do NOT receive checklist
    disc_item = next(item for item in outsider.get('/v1/discover?q=Signage').json() if item['id'] == pid)
    assert 'checklist' not in disc_item['roles'][0]
    assert 'checklist' not in outsider.get(f'/v1/projects/{pid}/community').json()['roles'][0]

    # vol_req requests 'prep' (unconfirmed) + pledges supply -> checklist stays hidden until confirmed
    assert post_community(vol_req, pid, 'request_role', {'role_id': 'prep'}).status_code == 200
    assert post_community(vol_req, pid, 'pledge', {'supply_id': 'stakes', 'quantity': 4}).status_code == 200
    assert 'checklist' not in vol_req.get(f'/v1/projects/{pid}/community').json()['roles'][0]

    # Trigger proposal & invite for vol_inv on 'coord' so pending_invitations populates
    assert post_community(host, pid, 'find_volunteers', {}).status_code == 200
    proposals = host.get(f'/v1/projects/{pid}/community').json()['host']['recruitment']['proposals']
    coord_prop = next(p for p in proposals if p['user_id'] == vol_inv_id and p['role_id'] == 'coord')
    assert post_community(host, pid, 'invite_volunteer', {'proposal_id': coord_prop['id']}).status_code == 200

    # vol_req pipeline shows role_requests + supply_pledges
    apps_before = vol_req.get('/v1/me/applications').json()
    assert len(apps_before['role_requests']) == 1 and apps_before['role_requests'][0]['role_id'] == 'prep'
    assert len(apps_before['supply_pledges']) == 1 and apps_before['supply_pledges'][0]['quantity'] == 4
    assert apps_before['confirmed_roles'] == []

    # vol_inv sees pending invitation in pipeline
    inv_apps = vol_inv.get('/v1/me/applications').json()
    assert any(item['project_id'] == pid and item['role_id'] == 'coord' for item in inv_apps['pending_invitations'])

    # Host confirms vol_req; vol_wait joins full 'prep' waitlist
    sid = host.get(f'/v1/projects/{pid}/community').json()['host']['role_signups'][0]['id']
    assert post_community(host, pid, 'confirm_role', {'signup_id': sid}).status_code == 200
    assert vol_wait.post(f'/v1/projects/{pid}/waitlist', json={'action': 'join', 'role_id': 'prep'}).status_code == 200

    # Confirmed volunteer sees checklist in both detail and /v1/me/applications
    vol_detail = vol_req.get(f'/v1/projects/{pid}/community').json()
    assert vol_detail['roles'][0]['checklist'] == ['Bring work gloves', 'Arrive 10m early']
    assert 'checklist' not in vol_detail['roles'][1]

    apps_after = vol_req.get('/v1/me/applications').json()
    assert apps_after['role_requests'] == []
    assert apps_after['confirmed_roles'][0]['checklist'] == ['Bring work gloves', 'Arrive 10m early']

    wait_apps = vol_wait.get('/v1/me/applications').json()
    assert len(wait_apps['waitlist_entries']) == 1 and wait_apps['waitlist_entries'][0]['position'] == 1

    # Duplicating preserves checklist on cloned role
    dup_id = host.post(f'/v1/projects/{pid}/duplicate').json()['id']
    dup = host.get(f'/v1/projects/{dup_id}/community').json()
    assert dup['roles'][0]['checklist'] == ['Bring work gloves', 'Arrive 10m early']


def test_onsite_checkin_code_security_and_idempotency():
    limits.clear()
    tag = uuid4().hex[:8]
    host, _ = make_user('Check Host', f'chk-host-{tag}@ops.test')
    vol1, _ = make_user('Check Vol', f'chk-v1-{tag}@ops.test')
    outsider, _ = make_user('Check Out', f'chk-out-{tag}@ops.test')

    start = datetime.now(timezone.utc) - timedelta(minutes=20)
    end = start + timedelta(hours=3)
    ev = host.post('/v1/community', json={
        'title': 'Park Pavilion Assembly',
        'goal': 'Assemble shaded picnic tables and check tools back into the shed.',
        'category': 'Neighborhood',
        'visibility': 'public',
        'starts_at': start.isoformat(),
        'ends_at': end.isoformat(),
        'timezone': 'America/Los_Angeles',
        'location': {'venue': 'Larkin Park', 'city': 'Claremont', 'region': 'California', 'country': 'United States'},
        'roles': [{'id': 'build', 'title': 'Builder', 'description': 'Assist assembly.', 'slots': 2, 'minutes': 90, 'skills': []}],
    })
    assert ev.status_code == 200
    pid = ev.json()['id']

    assert post_community(vol1, pid, 'request_role', {'role_id': 'build'}).status_code == 200
    sid = host.get(f'/v1/projects/{pid}/community').json()['host']['role_signups'][0]['id']
    assert post_community(host, pid, 'confirm_role', {'signup_id': sid}).status_code == 200

    # Confirmed volunteer cannot issue check-in codes
    assert vol1.post(f'/v1/projects/{pid}/checkin-token').status_code == 403
    assert outsider.post(f'/v1/projects/{pid}/checkin-token').status_code == 403

    # Host issues 15-min rotating check-in code
    tok_res = host.post(f'/v1/projects/{pid}/checkin-token')
    assert tok_res.status_code == 200, tok_res.text
    sess = tok_res.json()
    assert sess['code'].startswith('LH-') and len(sess['token']) >= 16

    # Roster shows active session to host
    assert host.get(f'/v1/projects/{pid}/service').json()['checkin_session']['code'] == sess['code']

    # Outsider rejected with 403 even with valid code; wrong code rejected with 403
    assert outsider.post(f'/v1/projects/{pid}/checkin', json={'code': sess['code']}).status_code == 403
    assert vol1.post(f'/v1/projects/{pid}/checkin', json={'code': 'LH-0000'}).status_code == 403

    # Case-insensitive code check-in succeeds
    res1 = vol1.post(f'/v1/projects/{pid}/checkin', json={'code': f"  {sess['code'].lower()}  "})
    assert res1.status_code == 200, res1.text
    assert res1.json()['already_checked_in'] is False and res1.json()['status'] == 'present'

    # Idempotent token re-scan does not duplicate audit/attendance rows
    res2 = vol1.post(f'/v1/projects/{pid}/checkin', json={'token': sess['token']})
    assert res2.status_code == 200 and res2.json()['already_checked_in'] is True

    # Self check-in does NOT award verified hours or Community Points
    imp = vol1.get('/v1/impact').json()
    assert imp['minutes'] == 0 and imp['events'] == 0 and imp['community_points'] == 0

    svc = host.get(f'/v1/projects/{pid}/service').json()
    assert svc['rows'][0]['attendance'] == 'present'
    assert sum(1 for a in svc['audit'] if a['action'] == 'self_check_in') == 1

    # Expired code returns 409
    with SessionLocal() as db:
        proj = db.get(Project, pid)
        st = copy.deepcopy(proj.state)
        st['service_tracking']['checkin_session']['expires_at'] = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
        proj.state = st
        db.commit()
    assert vol1.post(f'/v1/projects/{pid}/checkin', json={'code': sess['code']}).status_code == 409


def test_organizer_reports_csv_and_isolation():
    limits.clear()
    tag = uuid4().hex[:8]
    host, host_id = make_user('Report Host', f'rep-host-{tag}@ops.test')
    other, _ = make_user('Other Host', f'rep-other-{tag}@ops.test')
    vol1, vol1_id = make_user('Report Vol 1', f'rep-v1-{tag}@ops.test')
    approved(host, {'id': host_id})

    # Equipment asset excluded from organizer reports
    assert host.post('/v1/equipment', json={
        'title': 'Wheelbarrow Fleet',
        'description': 'Heavy garden wheelbarrows.',
        'quantity': 2,
        'location': {'city': 'Claremont', 'venue': 'Park Shed'},
        'terms': 'Return cleaned by 5pm.',
    }).status_code == 200

    # Other organizer project must be isolated
    other_ev = other.post('/v1/community', json={
        'title': 'Other Private Event',
        'goal': 'Unrelated neighborhood activity by another host.',
        'category': 'Education',
        'visibility': 'public',
        'timezone': 'America/Los_Angeles',
        'location': {'venue': 'Library', 'city': 'Claremont', 'region': 'California', 'country': 'United States'},
        'roles': [{'id': 'greeter', 'title': 'Greeter', 'description': 'Welcome guests.', 'slots': 2, 'minutes': 60, 'skills': []}],
    })
    assert other_ev.status_code == 200

    start = datetime.now(timezone.utc) - timedelta(hours=2)
    end = start + timedelta(hours=5)
    ev = host.post('/v1/community', json={
        'title': '=SUM(A1:B2) Garden Shift',
        'goal': 'Weed raised beds and track pantry produce harvest weights.',
        'category': 'Environment',
        'visibility': 'public',
        'starts_at': start.isoformat(),
        'ends_at': end.isoformat(),
        'timezone': 'America/Los_Angeles',
        'location': {'venue': 'Community Garden', 'city': 'Claremont', 'region': 'California', 'country': 'United States'},
        'roles': [{'id': 'weed', 'title': 'Gardener', 'description': 'Weed beds.', 'slots': 2, 'minutes': 60, 'skills': []}],
        'supplies': [{'id': 'soil', 'title': 'Potting soil', 'description': 'Organic bags.', 'kind': 'donate', 'quantity': 5, 'unit': 'bags'}],
    })
    assert ev.status_code == 200, ev.text
    pid = ev.json()['id']

    assert post_community(vol1, pid, 'request_role', {'role_id': 'weed'}).status_code == 200
    sid = host.get(f'/v1/projects/{pid}/community').json()['host']['role_signups'][0]['id']
    assert post_community(host, pid, 'confirm_role', {'signup_id': sid}).status_code == 200
    assert post_community(vol1, pid, 'pledge', {'supply_id': 'soil', 'quantity': 3}).status_code == 200
    pledge_id = host.get(f'/v1/projects/{pid}/community').json()['host']['supply_pledges'][0]['id']
    assert post_community(host, pid, 'fulfill', {'pledge_id': pledge_id, 'quantity': 3}).status_code == 200

    # Verify 75 minutes via /service verify
    rev = host.get(f'/v1/projects/{pid}/community').json()['revision']
    assert host.post(f'/v1/projects/{pid}/service', json={
        'revision': rev,
        'action': 'verify',
        'data': {'signup_ids': [sid], 'minutes_by_signup': {sid: 75}},
        'request_key': str(uuid4()),
    }).status_code == 200

    rep = host.get('/v1/organizer/reports').json()
    assert rep['totals']['registered'] == 1
    assert rep['totals']['confirmed'] == 1
    assert rep['totals']['verified_minutes'] == 75
    assert rep['totals']['goods_received'] == 3
    assert rep['totals']['avg_fill_rate_pct'] == 50
    assert len(rep['by_event']) == 1 and rep['by_event'][0]['project_id'] == pid
    assert rep['by_volunteer'][0]['user_id'] == vol1_id and rep['by_volunteer'][0]['verified_minutes'] == 75
    assert len(rep['by_month']) == 1

    # Date range filter & validation
    local_day = start.astimezone(ZoneInfo('America/Los_Angeles')).date()
    future_from = (local_day + timedelta(days=5)).isoformat()
    assert host.get(f'/v1/organizer/reports?from_date={future_from}').json()['by_event'] == []
    assert host.get('/v1/organizer/reports?from_date=not-a-date').status_code == 422

    # CSV export includes spreadsheet formula-injection protection ('=SUM...)
    csv_res = host.get('/v1/organizer/reports.csv')
    assert csv_res.status_code == 200
    text = csv_res.content.decode('utf-8-sig')
    rows = list(csv.reader(io.StringIO(text)))
    assert rows[0][0] == 'opportunity_title'
    assert rows[1][0] == "'=SUM(A1:B2) Garden Shift"
    assert rows[1][7] == '75'


def test_optional_withdrawal_reason_and_noshow_followup():
    limits.clear()
    tag = uuid4().hex[:8]
    host, _ = make_user('Follow Host', f'fu-host-{tag}@ops.test')
    vol1, _ = make_user('Follow NoShow', f'fu-ns-{tag}@ops.test')
    vol2, _ = make_user('Follow Present', f'fu-ok-{tag}@ops.test')
    vol3, _ = make_user('Follow WithReason', f'fu-wr-{tag}@ops.test')
    vol4, _ = make_user('Follow NoReason', f'fu-nr-{tag}@ops.test')

    start = datetime.now(timezone.utc) - timedelta(hours=1)
    end = start + timedelta(hours=3)
    ev = host.post('/v1/community', json={
        'title': 'Neighborhood Compost Turning',
        'goal': 'Turn community compost bays and bag finished soil for residents.',
        'category': 'Environment',
        'visibility': 'public',
        'starts_at': start.isoformat(),
        'ends_at': end.isoformat(),
        'timezone': 'America/Los_Angeles',
        'location': {'venue': 'Compost Yard', 'city': 'Claremont', 'region': 'California', 'country': 'United States'},
        'roles': [{'id': 'turn', 'title': 'Compost Helper', 'description': 'Turn bays.', 'slots': 5, 'minutes': 60, 'skills': []}],
    })
    assert ev.status_code == 200
    pid = ev.json()['id']

    for client in (vol1, vol2, vol3, vol4):
        assert post_community(client, pid, 'request_role', {'role_id': 'turn'}).status_code == 200

    signups = host.get(f'/v1/projects/{pid}/community').json()['host']['role_signups']
    for s in signups:
        assert post_community(host, pid, 'confirm_role', {'signup_id': s['id']}).status_code == 200

    # Check empty no_shows audience rejected with 422 before marking anyone no_show
    assert post_community(host, pid, 'announce', {
        'subject': 'Checking in', 'body': 'Hope everything is okay.', 'audience': 'no_shows',
    }).status_code == 422

    # vol3 withdraws with optional reason; vol4 withdraws without reason
    s3 = next(s for s in signups if s['name'] == 'Follow WithReason')['id']
    s4 = next(s for s in signups if s['name'] == 'Follow NoReason')['id']
    assert post_community(vol3, pid, 'withdraw_role', {'signup_id': s3, 'reason': 'Train delay this morning'}).status_code == 200
    assert post_community(vol4, pid, 'withdraw_role', {'signup_id': s4}).status_code == 200

    after_wd = host.get(f'/v1/projects/{pid}/community').json()['host']['role_signups']
    assert next(s for s in after_wd if s['id'] == s3)['withdrawal_reason'] == 'Train delay this morning'
    assert 'withdrawal_reason' not in next(s for s in after_wd if s['id'] == s4)

    # Mark vol1 as no_show; leave vol2 confirmed
    s1 = next(s for s in signups if s['name'] == 'Follow NoShow')['id']
    rev = host.get(f'/v1/projects/{pid}/community').json()['revision']
    assert host.post(f'/v1/projects/{pid}/service', json={
        'revision': rev,
        'action': 'mark_attendance',
        'data': {'signup_ids': [s1], 'mark': 'no_show'},
        'request_key': str(uuid4()),
    }).status_code == 200

    ns_ann = post_community(host, pid, 'announce', {
        'subject': 'We missed you today',
        'body': 'Let us know if you want to reschedule for next weekend.',
        'audience': 'no_shows',
    })
    assert ns_ann.status_code == 200, ns_ann.text
    assert any(m['subject'] == 'We missed you today' for m in vol1.get('/v1/inbox').json())
    assert not any(m['subject'] == 'We missed you today' for m in vol2.get('/v1/inbox').json())
    assert not any(m['subject'] == 'We missed you today' for m in host.get('/v1/inbox').json())
