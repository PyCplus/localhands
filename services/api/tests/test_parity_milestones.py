"""Tests for Organizer Overview Hub, Segmented Announcements, and Safe Opportunity Duplication."""
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from app.main import app, limits
from test_inventory import RULES, item_offer
from test_resource_map import approved


def make_user(name, email, skills=None):
    client = TestClient(app)
    res = client.post('/v1/auth/register', json={
        'name': name,
        'email': email,
        'password': 'parity-password-2026',
        'confirmation_password': 'parity-password-2026',
    })
    assert res.status_code == 200, res.text
    prof = client.get('/v1/profile').json()
    prof.update(
        city='Claremont',
        region='California',
        country='United States',
        skills=skills if skills is not None else ['Coordination', 'Logistics'],
        matching_opt_in=True,
        matching_available=True,
        matching_capacity_minutes=480,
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


def test_organizer_overview_counts_and_isolation():
    limits.clear()
    tag = uuid4().hex[:8]
    host, host_id = make_user('Overview Host', f'ov-host-{tag}@parity.test')
    other_host, _ = make_user('Other Host', f'ov-other-{tag}@parity.test')
    vol1, _ = make_user('Overview Vol 1', f'ov-v1-{tag}@parity.test')
    vol2, _ = make_user('Overview Vol 2', f'ov-v2-{tag}@parity.test')
    vol3, _ = make_user('Overview Vol 3', f'ov-v3-{tag}@parity.test')

    # Initially volunteer hosts nothing
    assert vol1.get('/v1/organizer/overview').json()['hosted_count'] == 0

    # Create an equipment asset for host (must NOT count in overview hosted_count)
    approved(host, {'id': host_id})
    eq = host.post('/v1/equipment', json={
        'title': 'Community Folding Tables',
        'description': 'Heavy duty folding tables for neighborhood events.',
        'quantity': 4,
        'location': {'city': 'Claremont', 'venue': 'Library Storage'},
        'terms': 'Reserve 48 hours ahead and wipe clean after return.',
    })
    assert eq.status_code == 200, eq.text

    start = datetime.now(timezone.utc) + timedelta(days=3)
    end = start + timedelta(hours=3)
    ev = host.post('/v1/community', json={
        'title': 'Park Cleanup Morning',
        'goal': 'Sweep pathways and collect recyclables around the neighborhood park.',
        'category': 'Environment',
        'visibility': 'public',
        'starts_at': start.isoformat(),
        'ends_at': end.isoformat(),
        'timezone': 'America/Los_Angeles',
        'location': {'venue': 'Memorial Park', 'city': 'Claremont', 'region': 'California', 'country': 'United States'},
        'roles': [
            {'id': 'lead', 'title': 'Check-in Lead', 'description': 'Welcome arrivals.', 'slots': 1, 'minutes': 90, 'skills': []},
            {'id': 'sweep', 'title': 'Trail Sweeper', 'description': 'Clear trail litter.', 'slots': 2, 'minutes': 90, 'skills': []},
        ],
    })
    assert ev.status_code == 200, ev.text
    pid = ev.json()['id']

    # Second ongoing goal so vol1 can submit a pending hour claim without future service dates
    goal_res = host.post('/v1/community', json={
        'title': 'Tool Shed Cataloging',
        'goal': 'Inventory shared garden tools and label shelves.',
        'category': 'Neighborhood',
        'visibility': 'public',
        'timezone': 'America/Los_Angeles',
        'location': {'venue': 'Garden Shed', 'city': 'Claremont', 'region': 'California', 'country': 'United States'},
        'roles': [{'id': 'cat', 'title': 'Cataloger', 'description': 'Label tools.', 'slots': 1, 'minutes': 60, 'skills': []}],
    })
    assert goal_res.status_code == 200, goal_res.text
    goal_pid = goal_res.json()['id']

    # Other host creates a separate project that must remain isolated from host's overview
    other_ev = other_host.post('/v1/community', json={
        'title': 'Other Host Workshop',
        'goal': 'Separate organization project.',
        'category': 'Education',
        'visibility': 'public',
        'starts_at': start.isoformat(),
        'ends_at': end.isoformat(),
        'timezone': 'America/Los_Angeles',
        'location': {'venue': 'Town Hall', 'city': 'Claremont', 'region': 'California', 'country': 'United States'},
        'roles': [{'id': 'help', 'title': 'Greeter', 'description': 'Greet guests.', 'slots': 2, 'minutes': 60, 'skills': []}],
    })
    assert other_ev.status_code == 200
    assert vol1.post(f"/v1/projects/{other_ev.json()['id']}/community", json={
        'revision': 0, 'action': 'request_role', 'data': {'role_id': 'help'},
    }).status_code == 200

    # vol1 fills 'lead' on upcoming event and 'cat' on ongoing goal, submitting an hour claim on the ongoing goal
    assert post_community(vol1, pid, 'request_role', {'role_id': 'lead'}).status_code == 200
    lead_signup = host.get(f'/v1/projects/{pid}/community').json()['host']['role_signups'][0]['id']
    assert post_community(host, pid, 'confirm_role', {'signup_id': lead_signup}).status_code == 200

    assert post_community(vol1, goal_pid, 'request_role', {'role_id': 'cat'}).status_code == 200
    cat_signup = host.get(f'/v1/projects/{goal_pid}/community').json()['host']['role_signups'][0]['id']
    assert post_community(host, goal_pid, 'confirm_role', {'signup_id': cat_signup}).status_code == 200

    day = datetime.now(ZoneInfo('America/Los_Angeles')).date().isoformat()
    claim_rev = vol1.get(f'/v1/projects/{goal_pid}/community').json()['revision']
    claim = vol1.post(f'/v1/projects/{goal_pid}/service', json={
        'revision': claim_rev,
        'action': 'claim',
        'data': {'minutes': 60, 'service_date': day, 'description': 'Prepared signage and labeled garden tool racks.'},
        'request_key': str(uuid4()),
    })
    assert claim.status_code == 200, claim.text

    assert vol2.post(f'/v1/projects/{pid}/waitlist', json={'action': 'join', 'role_id': 'lead'}).status_code == 200
    assert post_community(vol3, pid, 'request_role', {'role_id': 'sweep'}).status_code == 200

    overview = host.get('/v1/organizer/overview').json()
    assert overview['hosted_count'] == 2
    assert overview['upcoming_events'] == 1
    assert overview['pending_applications'] == 1
    assert overview['pending_hour_claims'] == 1
    assert overview['at_risk_roles'] == 2
    assert overview['waitlist_waiting'] == 1
    action_kinds = {item['kind'] for item in overview['action_items']}
    assert {'claims', 'applications', 'at_risk'} <= action_kinds
    assert {item['project_id'] for item in overview['action_items']} <= {pid, goal_pid}

    # Volunteer still sees zero hosted projects
    assert vol1.get('/v1/organizer/overview').json()['hosted_count'] == 0


def test_segmented_waitlist_and_verified_announcements():
    limits.clear()
    tag = uuid4().hex[:8]
    host, _ = make_user('Seg Host', f'seg-host-{tag}@parity.test')
    vol_verified, _ = make_user('Seg Verified', f'seg-ver-{tag}@parity.test')
    vol_confirmed, _ = make_user('Seg Confirmed', f'seg-conf-{tag}@parity.test')
    vol_requested, _ = make_user('Seg Requested', f'seg-req-{tag}@parity.test')
    vol_wait, _ = make_user('Seg Waitlist', f'seg-wait-{tag}@parity.test')

    start = datetime.now(timezone.utc) - timedelta(hours=2)
    end = datetime.now(timezone.utc) + timedelta(hours=2)
    ev = host.post('/v1/community', json={
        'title': 'Community Garden Harvest',
        'goal': 'Harvest seasonal greens and box them for local pantry delivery.',
        'category': 'Environment',
        'visibility': 'public',
        'starts_at': start.isoformat(),
        'ends_at': end.isoformat(),
        'timezone': 'America/Los_Angeles',
        'location': {'venue': 'Huerta Garden', 'city': 'Claremont', 'region': 'California', 'country': 'United States'},
        'roles': [
            {'id': 'harvest', 'title': 'Harvester', 'description': 'Pick greens.', 'slots': 2, 'minutes': 60, 'skills': []},
            {'id': 'pack', 'title': 'Box Packer', 'description': 'Pack produce crates.', 'slots': 1, 'minutes': 60, 'skills': []},
        ],
    })
    assert ev.status_code == 200, ev.text
    pid = ev.json()['id']

    # Empty waitlist and empty verified return 422
    assert post_community(host, pid, 'announce', {
        'subject': 'Empty check', 'body': 'Should fail cleanly with 422.', 'audience': 'waitlist',
    }).status_code == 422
    assert post_community(host, pid, 'announce', {
        'subject': 'Empty verified', 'body': 'Should also fail with 422.', 'audience': 'verified',
    }).status_code == 422

    # vol_verified confirms + receives attendance credit on 'harvest'
    assert post_community(vol_verified, pid, 'request_role', {'role_id': 'harvest'}).status_code == 200
    s_ver = host.get(f'/v1/projects/{pid}/community').json()['host']['role_signups'][0]['id']
    assert post_community(host, pid, 'confirm_role', {'signup_id': s_ver}).status_code == 200
    assert post_community(host, pid, 'attendance', {'signup_id': s_ver, 'minutes': 60}).status_code == 200

    # vol_requested remains pending on 'harvest'
    assert post_community(vol_requested, pid, 'request_role', {'role_id': 'harvest'}).status_code == 200

    # vol_confirmed fills 'pack' (confirmed, NOT attended); vol_wait joins 'pack' waitlist
    assert post_community(vol_confirmed, pid, 'request_role', {'role_id': 'pack'}).status_code == 200
    pack_signups = [s for s in host.get(f'/v1/projects/{pid}/community').json()['host']['role_signups'] if s['role_id'] == 'pack']
    assert post_community(host, pid, 'confirm_role', {'signup_id': pack_signups[0]['id']}).status_code == 200
    assert vol_wait.post(f'/v1/projects/{pid}/waitlist', json={'action': 'join', 'role_id': 'pack'}).status_code == 200

    # Announce to waitlist -> only vol_wait receives it
    wl_res = post_community(host, pid, 'announce', {
        'subject': 'Waitlist update for packing crew',
        'body': 'We may add an afternoon packing table if a spot opens.',
        'audience': 'waitlist',
    })
    assert wl_res.status_code == 200, wl_res.text
    assert any(m['subject'] == 'Waitlist update for packing crew' for m in vol_wait.get('/v1/inbox').json())
    for client in (host, vol_verified, vol_confirmed, vol_requested):
        assert not any(m['subject'] == 'Waitlist update for packing crew' for m in client.get('/v1/inbox').json())

    # Announce to verified volunteers -> only vol_verified receives it
    ver_res = post_community(host, pid, 'announce', {
        'subject': 'Thank you for harvesting today!',
        'body': 'Thank you for helping harvest 40 crates of greens this morning.',
        'audience': 'verified',
    })
    assert ver_res.status_code == 200, ver_res.text
    assert any(m['subject'] == 'Thank you for harvesting today!' for m in vol_verified.get('/v1/inbox').json())
    for client in (host, vol_confirmed, vol_requested, vol_wait):
        assert not any(m['subject'] == 'Thank you for harvesting today!' for m in client.get('/v1/inbox').json())


def test_duplicate_opportunity_as_clean_private_draft():
    limits.clear()
    tag = uuid4().hex[:8]
    host, host_id = make_user('Dup Host', f'dup-host-{tag}@parity.test')
    vol1, _ = make_user('Dup Vol 1', f'dup-v1-{tag}@parity.test')
    vol2, _ = make_user('Dup Vol 2', f'dup-v2-{tag}@parity.test')
    outsider, _ = make_user('Dup Outsider', f'dup-out-{tag}@parity.test')
    approved(host, {'id': host_id})

    start = datetime.now(timezone.utc) - timedelta(hours=1)
    end = start + timedelta(hours=4)
    orig = host.post('/v1/community', json={
        'title': 'Winter Pantry Hygiene Drive',
        'goal': 'Collect sealed hygiene kits and pack neighborhood distribution totes.',
        'category': 'Food & essentials',
        'visibility': 'public',
        'starts_at': start.isoformat(),
        'ends_at': end.isoformat(),
        'timezone': 'America/Los_Angeles',
        'location': {'venue': 'Oak Street Pantry', 'city': 'Claremont', 'region': 'California', 'country': 'United States'},
        'roles': [{'id': 'pack', 'title': 'Kit Packer', 'description': 'Assemble totes.', 'slots': 1, 'minutes': 60, 'skills': []}],
        'supplies': [{'id': 'soap', 'title': 'Sealed soap kit', 'description': 'New unopened soap.', 'kind': 'donate', 'item_category': 'Hygiene', 'quantity': 20, 'unit': 'kits'}],
    })
    assert orig.status_code == 200, orig.text
    pid = orig.json()['id']
    orig_role_id = orig.json()['roles'][0]['id']
    orig_supply_id = orig.json()['supplies'][0]['id']

    assert post_community(host, pid, 'set_supply_policy', {'supply_id': orig_supply_id, 'policy': RULES}).status_code == 200
    assert post_community(vol1, pid, 'request_role', {'role_id': orig_role_id}).status_code == 200
    s1 = host.get(f'/v1/projects/{pid}/community').json()['host']['role_signups'][0]['id']
    assert post_community(host, pid, 'confirm_role', {'signup_id': s1}).status_code == 200
    assert vol2.post(f'/v1/projects/{pid}/waitlist', json={'action': 'join', 'role_id': orig_role_id}).status_code == 200

    day = start.astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
    claim_rev = vol1.get(f'/v1/projects/{pid}/community').json()['revision']
    assert vol1.post(f'/v1/projects/{pid}/service', json={
        'revision': claim_rev,
        'action': 'claim',
        'data': {'minutes': 45, 'service_date': day, 'description': 'Staged tables before kit packing shift.'},
        'request_key': str(uuid4()),
    }).status_code == 200
    assert post_community(vol1, pid, 'pledge', {
        'supply_id': orig_supply_id, 'quantity': 4, 'item_offer': item_offer(),
    }).status_code == 200
    assert post_community(host, pid, 'announce', {
        'subject': 'Door code for volunteers', 'body': 'Use side alley gate #4B on arrival.', 'audience': 'confirmed',
    }).status_code == 200

    # Non-owner gets 403 on public project
    assert vol1.post(f'/v1/projects/{pid}/duplicate').status_code == 403
    assert outsider.post(f'/v1/projects/{pid}/duplicate').status_code == 403

    # Quick help request cannot be duplicated -> 409
    help_req = host.post('/v1/community', json={
        'title': 'Carry crates upstairs',
        'goal': 'Help carry two medium pantry crates to the second floor.',
        'category': 'Neighborhood',
        'visibility': 'public',
        'help_request': True,
        'starts_at': start.isoformat(),
        'ends_at': end.isoformat(),
        'timezone': 'America/Los_Angeles',
        'location': {'venue': 'Oak Street Pantry', 'city': 'Claremont', 'region': 'California', 'country': 'United States'},
        'roles': [{'id': 'helper', 'title': 'Helper', 'description': 'Carry two crates.', 'slots': 1, 'minutes': 30, 'skills': []}],
        'supplies': [],
        'meeting_instructions': 'Call organizer cell upon arrival at back stairs.',
    })
    assert help_req.status_code == 200, help_req.text
    assert host.post(f"/v1/projects/{help_req.json()['id']}/duplicate").status_code == 409

    # Owner duplicates -> clean private undated draft
    dup_res = host.post(f'/v1/projects/{pid}/duplicate')
    assert dup_res.status_code == 200, dup_res.text
    dup_id = dup_res.json()['id']
    assert dup_id != pid
    dup = host.get(f'/v1/projects/{dup_id}/community').json()
    assert dup['title'] == 'Copy of Winter Pantry Hygiene Drive'
    assert dup['visibility'] == 'private'
    assert dup['starts_at'] is None
    assert dup['ends_at'] is None
    assert dup['roles'][0]['id'] != orig_role_id
    assert dup['supplies'][0]['id'] != orig_supply_id
    assert dup['supplies'][0]['acceptance']['collection_hours'] == RULES['collection_hours']
    assert dup['host']['role_signups'] == []
    assert dup['host']['supply_pledges'] == []
    assert dup['host']['announcements'] == []
    assert 'meeting_instructions' not in dup
    assert len(dup['host']['members']) == 1 and dup['host']['members'][0]['id'] == host_id

    dup_wl = host.get(f"/v1/projects/{dup['id']}/waitlist").json()['roles']
    assert all(len(bucket.get('offers', [])) == 0 and bucket.get('waiting_count', 0) == 0 for bucket in dup_wl.values())
    dup_service = host.get(f"/v1/projects/{dup['id']}/service").json()
    assert dup_service['rows'] == [] and dup_service['claims'] == []

    # Private draft returns 404 to non-owners attempting duplicate
    assert outsider.post(f"/v1/projects/{dup['id']}/duplicate").status_code == 404
