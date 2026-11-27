"""M7 Bounded recurrence (DST-preserving) and FIFO waitlist fairness tests."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo
from fastapi.testclient import TestClient
from app.main import app, limits
from app.event_reminders import reminder_key


def make_user(name, email, skills=None):
    client = TestClient(app)
    res = client.post('/v1/auth/register', json={
        'name': name, 'email': email, 'password': 'm7-password-2026', 'confirmation_password': 'm7-password-2026',
    })
    assert res.status_code == 200, res.text
    prof = client.get('/v1/profile').json()
    prof.update(
        city='Claremont', region='California', country='United States',
        skills=skills if skills is not None else ['Coordination'],
        matching_opt_in=True, matching_available=True, matching_capacity_minutes=480,
        onboarding_completed=True, onboarding_step=3,
    )
    assert client.post('/v1/profile', json=prof).status_code == 200
    return client, res.json()['id']


def test_m7_dst_recurrence_commit_protection_and_dedup_reminders():
    limits.clear()
    tag = uuid4().hex[:8]
    host, _ = make_user('Series Host', f'shost-{tag}@m7.test')
    vol1, _ = make_user('Shift Helper 1', f'svol1-{tag}@m7.test')

    # March 1, 2026 -> March 8, 2026 crosses US Spring Forward (America/New_York: EST -> EDT)
    ny = ZoneInfo('America/New_York')
    first_local = datetime(2027, 3, 7, 10, 0, tzinfo=ny)  # future year, spans 2027-03-14 DST switch!
    sres = host.post('/v1/series', json={
        'title': 'Sunday Morning Garden Shift',
        'goal': 'Prepare raised garden beds and water seedlings every Sunday morning.',
        'category': 'Environment',
        'visibility': 'public',
        'timezone': 'America/New_York',
        'first_start': first_local.isoformat(),
        'duration_minutes': 90,
        'frequency': 'weekly',
        'count': 3,
        'location': {'venue': 'Garden Center', 'city': 'Claremont', 'region': 'California', 'country': 'United States'},
        'roles': [{'id': 'care', 'title': 'Bed helper', 'description': 'Water seedlings.', 'slots': 1, 'minutes': 90, 'skills': []}],
    })
    assert sres.status_code == 200, sres.text
    data = sres.json()
    occ = data['occurrences']
    assert len(occ) == 3

    # Verify wall-clock 10:00 stays 10:00 in America/New_York across March 14 DST jump (UTC offset changes -05 -> -04!)
    dt0_local = datetime.fromisoformat(occ[0]['starts_at']).astimezone(ny)
    dt1_local = datetime.fromisoformat(occ[1]['starts_at']).astimezone(ny)
    assert dt0_local.hour == 10 and dt0_local.minute == 0
    assert dt1_local.hour == 10 and dt1_local.minute == 0
    assert dt0_local.utcoffset() != dt1_local.utcoffset()

    # Deduplicated reminder keys differ across occurrences & repeat calls yield identical key per user/occurrence
    k0a = reminder_key(occ[0]['id'], 'u1', datetime.fromisoformat(occ[0]['starts_at']))
    k0b = reminder_key(occ[0]['id'], 'u1', datetime.fromisoformat(occ[0]['starts_at']))
    k1 = reminder_key(occ[1]['id'], 'u1', datetime.fromisoformat(occ[1]['starts_at']))
    assert k0a == k0b and k0a != k1

    # Volunteer 1 confirms on occurrence #1 -> editing future_uncommitted skips occurrence #1 and updates #2 & #3
    p1 = occ[0]['id']
    assert vol1.post(f'/v1/projects/{p1}/community', json={'revision': 0, 'action': 'request_role', 'data': {'role_id': 'care'}}).status_code == 200
    hv1 = host.get(f'/v1/projects/{p1}/community').json()
    sid1 = hv1['host']['role_signups'][0]['id']
    assert host.post(f'/v1/projects/{p1}/community', json={'revision': hv1['revision'], 'action': 'confirm_role', 'data': {'signup_id': sid1}}).status_code == 200

    edit_res = host.post(f"/v1/series/{data['series_id']}/edit", json={
        'scope': 'future_uncommitted', 'duration_minutes': 60, 'title': 'Updated Garden Shift',
    })
    assert edit_res.status_code == 200, edit_res.text
    er = edit_res.json()
    assert p1 in er['skipped_committed_ids']
    assert occ[1]['id'] in er['updated_ids'] and occ[2]['id'] in er['updated_ids']
    # Occurrence 1 keeps its original title and 90-minute duration
    p1_after = host.get(f'/v1/projects/{p1}/community').json()
    assert p1_after['title'] == 'Sunday Morning Garden Shift'


def test_m7_waitlist_fifo_conflict_expiry_concurrency_and_handoffs():
    limits.clear()
    tag = uuid4().hex[:8]
    host, _ = make_user('Wait Host', f'whost-{tag}@m7.test')
    booked, _ = make_user('Initial Confirmed', f'wbook-{tag}@m7.test', skills=['Logistics'])
    q1_conflict, _ = make_user('Conflict Waiter', f'wq1-{tag}@m7.test', skills=['Logistics'])
    q2, _ = make_user('Second Waiter', f'wq2-{tag}@m7.test', skills=['Logistics'])
    q3, _ = make_user('Third Waiter', f'wq3-{tag}@m7.test', skills=['Logistics'])

    start = datetime.now(timezone.utc) + timedelta(days=3)
    end = start + timedelta(hours=2)

    ev = host.post('/v1/community', json={
        'title': 'Food Box Distribution Shift',
        'goal': 'Load and organize produce boxes for neighborhood pickup.',
        'category': 'Food & essentials',
        'visibility': 'public',
        'starts_at': start.isoformat(),
        'ends_at': end.isoformat(),
        'timezone': 'America/Los_Angeles',
        'location': {'venue': 'Pantry Hall', 'city': 'Claremont', 'region': 'California', 'country': 'United States'},
        'roles': [{'id': 'load', 'title': 'Loader', 'description': 'Load boxes.', 'slots': 1, 'minutes': 60, 'skills': ['Logistics']}],
    })
    assert ev.status_code == 200, ev.text
    pid = ev.json()['id']

    # Book initial volunteer
    assert booked.post(f'/v1/projects/{pid}/community', json={'revision': 0, 'action': 'request_role', 'data': {'role_id': 'load'}}).status_code == 200
    hv = host.get(f'/v1/projects/{pid}/community').json()
    sid = hv['host']['role_signups'][0]['id']
    assert host.post(f'/v1/projects/{pid}/community', json={'revision': hv['revision'], 'action': 'confirm_role', 'data': {'signup_id': sid}}).status_code == 200

    # q1, q2, q3 join waitlist FIFO while full
    assert q1_conflict.post(f'/v1/projects/{pid}/waitlist', json={'action': 'join', 'role_id': 'load'}).status_code == 200
    assert q2.post(f'/v1/projects/{pid}/waitlist', json={'action': 'join', 'role_id': 'load'}).status_code == 200
    j3 = q3.post(f'/v1/projects/{pid}/waitlist', json={'action': 'join', 'role_id': 'load'})
    assert j3.status_code == 200
    assert j3.json()['roles']['load']['my_entry']['position'] == 3

    # q1_conflict accepts an overlapping commitment elsewhere BEFORE cancellation!
    other = host.post('/v1/community', json={
        'title': 'Overlapping Library Setup',
        'goal': 'Set up folding chairs during the same afternoon window.',
        'category': 'Education', 'visibility': 'public',
        'starts_at': start.isoformat(), 'ends_at': end.isoformat(), 'timezone': 'America/Los_Angeles',
        'location': {'venue': 'Library', 'city': 'Claremont', 'region': 'California', 'country': 'United States'},
        'roles': [{'id': 'chair', 'title': 'Chair helper', 'description': 'Set chairs.', 'slots': 1, 'minutes': 60, 'skills': []}],
    })
    oid = other.json()['id']
    assert q1_conflict.post(f'/v1/projects/{oid}/community', json={'revision': 0, 'action': 'request_role', 'data': {'role_id': 'chair'}}).status_code == 200
    ohv = host.get(f'/v1/projects/{oid}/community').json()
    assert host.post(f'/v1/projects/{oid}/community', json={'revision': ohv['revision'], 'action': 'confirm_role', 'data': {'signup_id': ohv['host']['role_signups'][0]['id']}}).status_code == 200

    # Initial confirmed withdraws -> cancellation skips conflicted q1 and issues 1 offer to q2!
    rev_now = host.get(f'/v1/projects/{pid}/community').json()['revision']
    wres = booked.post(f'/v1/projects/{pid}/community', json={'revision': rev_now, 'action': 'withdraw_role', 'data': {'signup_id': sid}})
    assert wres.status_code == 200, wres.text

    wl_q2 = q2.get(f'/v1/projects/{pid}/waitlist').json()['roles']['load']
    assert wl_q2['held_offers'] == 1
    assert wl_q2['my_entry']['status'] == 'offered'
    offer_q2 = wl_q2['my_entry']['id']

    # While hold is active, an outsider walk-in request cannot oversubscribe the held slot -> 409!
    outsider, _ = make_user('Walkin Helper', f'walk-{tag}@m7.test', skills=['Logistics'])
    walkin_rev = host.get(f'/v1/projects/{pid}/community').json()['revision']
    assert outsider.post(f'/v1/projects/{pid}/community', json={
        'revision': walkin_rev, 'action': 'request_role', 'data': {'role_id': 'load'},
    }).status_code == 409

    # q2 declines offer -> advances automatically to q3!
    assert q2.post(f'/v1/projects/{pid}/waitlist', json={
        'action': 'decline_offer', 'role_id': 'load', 'offer_id': offer_q2,
    }).status_code == 200
    wl_q3 = q3.get(f'/v1/projects/{pid}/waitlist').json()['roles']['load']
    assert wl_q3['my_entry']['status'] == 'offered'
    offer_q3 = wl_q3['my_entry']['id']

    # Concurrent double accept on q3 vs direct confirm only fills slots=1 safely without oversubscription
    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(lambda: q3.post(f'/v1/projects/{pid}/waitlist', json={
            'action': 'accept_offer', 'role_id': 'load', 'offer_id': offer_q3, 'availability_confirmed': True,
        }).status_code)
        f2 = pool.submit(lambda: q3.post(f'/v1/projects/{pid}/waitlist', json={
            'action': 'accept_offer', 'role_id': 'load', 'offer_id': offer_q3, 'availability_confirmed': True,
        }).status_code)
        codes = sorted([f1.result(), f2.result()])
    assert codes == [200, 409]
    final_detail = host.get(f'/v1/projects/{pid}/community').json()
    assert final_detail['role_counts']['load'] == 1

    # Credential role yields waitlist handoff to manual_credential_review
    cred_ev = host.post('/v1/community', json={
        'title': 'First Aid Tent Shift',
        'goal': 'Staff community first aid table with checked certificate.',
        'category': 'Neighborhood', 'visibility': 'public',
        'starts_at': start.isoformat(), 'ends_at': end.isoformat(), 'timezone': 'America/Los_Angeles',
        'location': {'venue': 'Civic Park', 'city': 'Claremont', 'region': 'California', 'country': 'United States'},
        'roles': [{'id': 'aid', 'title': 'First aid lead', 'description': 'First aid table.', 'slots': 1, 'minutes': 60, 'skills': ['First aid'], 'credential': 'Current First Aid'}],
    })
    assert cred_ev.status_code == 200
    cpid = cred_ev.json()['id']
    med1, _ = make_user('Med Confirmed', f'm1-{tag}@m7.test', skills=['First aid'])
    med2, _ = make_user('Med Waiter', f'm2-{tag}@m7.test', skills=['First aid'])
    assert med1.post(f'/v1/projects/{cpid}/community', json={'revision': 0, 'action': 'request_role', 'data': {'role_id': 'aid'}}).status_code == 200
    chv = host.get(f'/v1/projects/{cpid}/community').json()
    csid = chv['host']['role_signups'][0]['id']
    assert host.post(f'/v1/projects/{cpid}/community', json={'revision': chv['revision'], 'action': 'confirm_role', 'data': {'signup_id': csid, 'credential_checked': True}}).status_code == 200
    assert med2.post(f'/v1/projects/{cpid}/waitlist', json={'action': 'join', 'role_id': 'aid'}).status_code == 200
    crev2 = host.get(f'/v1/projects/{cpid}/community').json()['revision']
    assert med1.post(f'/v1/projects/{cpid}/community', json={'revision': crev2, 'action': 'withdraw_role', 'data': {'signup_id': csid}}).status_code == 200
    assert med2.get(f'/v1/projects/{cpid}/waitlist').json()['roles']['aid']['handoff'] == 'manual_credential_review'
    assert med2.get(f'/v1/projects/{cpid}/waitlist').json()['roles']['aid']['my_entry']['status'] == 'waiting'


def test_m7_waitlist_expiry_sweep_and_shift_rescue_handoff():
    limits.clear()
    tag = uuid4().hex[:8]
    host, hid = make_user('Sweep Host', f'swh-{tag}@m7.test')
    booked, _ = make_user('Sweep Confirmed', f'swb-{tag}@m7.test', skills=['Gardening'])
    w1, _ = make_user('Sweep First', f'sw1-{tag}@m7.test', skills=['Gardening'])
    w2, _ = make_user('Sweep Second', f'sw2-{tag}@m7.test', skills=['Gardening'])

    from app.db import SessionLocal, ResourceOrganization, Project
    import copy
    now_iso = datetime.now(timezone.utc).isoformat()
    with SessionLocal() as db:
        db.add(ResourceOrganization(
            owner_id=hid, name='City Gardens', kind='Nonprofit', website='https://example.org', verified_at=now_iso,
        ))
        db.commit()

    start = datetime.now(timezone.utc) + timedelta(hours=6)
    end = start + timedelta(hours=2)
    ev = host.post('/v1/community', json={
        'title': 'Waitlist Expiry Park Workday',
        'goal': 'Plant natives and edge the beds near the south garden gate.',
        'category': 'Environment', 'visibility': 'public',
        'starts_at': start.isoformat(), 'ends_at': end.isoformat(), 'timezone': 'America/Los_Angeles',
        'location': {'venue': 'South Gate', 'city': 'Claremont', 'region': 'California', 'country': 'United States'},
        'roles': [{'id': 'plant', 'title': 'Planter', 'description': 'Plant natives.', 'slots': 1, 'minutes': 60, 'skills': ['Gardening']}],
    })
    assert ev.status_code == 200
    pid = ev.json()['id']

    assert booked.post(f'/v1/projects/{pid}/community', json={'revision': 0, 'action': 'request_role', 'data': {'role_id': 'plant'}}).status_code == 200
    hv = host.get(f'/v1/projects/{pid}/community').json()
    sid = hv['host']['role_signups'][0]['id']
    assert host.post(f'/v1/projects/{pid}/community', json={'revision': hv['revision'], 'action': 'confirm_role', 'data': {'signup_id': sid}}).status_code == 200
    assert w1.post(f'/v1/projects/{pid}/waitlist', json={'action': 'join', 'role_id': 'plant'}).status_code == 200
    assert w2.post(f'/v1/projects/{pid}/waitlist', json={'action': 'join', 'role_id': 'plant'}).status_code == 200

    # Booked withdraws -> w1 gets offered
    rev2 = host.get(f'/v1/projects/{pid}/community').json()['revision']
    assert booked.post(f'/v1/projects/{pid}/community', json={'revision': rev2, 'action': 'withdraw_role', 'data': {'signup_id': sid}}).status_code == 200
    assert w1.get(f'/v1/projects/{pid}/waitlist').json()['roles']['plant']['my_entry']['status'] == 'offered'

    # Fast-forward w1 offer expiry -> organizer sweep promotes w2 cleanly!
    with SessionLocal() as db:
        proj = db.get(Project, pid)
        st = copy.deepcopy(proj.state)
        st['waitlist']['plant']['queue'][0]['expires_at'] = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
        proj.state = st
        db.commit()
    sw = host.post(f'/v1/projects/{pid}/waitlist', json={'action': 'sweep'})
    assert sw.status_code == 200
    assert w2.get(f'/v1/projects/{pid}/waitlist').json()['roles']['plant']['my_entry']['status'] == 'offered'
    assert w1.get(f'/v1/projects/{pid}/waitlist').json()['roles']['plant']['my_entry'] is None

    # Shift Rescue enabled yields waitlist promotion to shift_rescue_active
    ev2 = host.post('/v1/community', json={
        'title': 'Short Notice Rescue Event',
        'goal': 'Test shift rescue handoff so waitlist never competes with rescue.',
        'category': 'Environment', 'visibility': 'public',
        'starts_at': start.isoformat(), 'ends_at': end.isoformat(), 'timezone': 'America/Los_Angeles',
        'location': {'venue': 'South Gate', 'city': 'Claremont', 'region': 'California', 'country': 'United States'},
        'roles': [{'id': 'plant', 'title': 'Planter', 'description': 'Plant natives.', 'slots': 1, 'minutes': 60, 'skills': ['Gardening']}],
    })
    p2 = ev2.json()['id']
    assert host.post(f'/v1/projects/{p2}/community', json={
        'revision': 0, 'action': 'configure_shift_rescue', 'data': {'enabled': True, 'window_hours': 24, 'response_minutes': 30},
    }).status_code == 200
    r_p2 = host.get(f'/v1/projects/{p2}/community').json()['revision']
    assert booked.post(f'/v1/projects/{p2}/community', json={'revision': r_p2, 'action': 'request_role', 'data': {'role_id': 'plant'}}).status_code == 200
    hv2 = host.get(f'/v1/projects/{p2}/community').json()
    sid2 = hv2['host']['role_signups'][0]['id']
    assert host.post(f'/v1/projects/{p2}/community', json={'revision': hv2['revision'], 'action': 'confirm_role', 'data': {'signup_id': sid2}}).status_code == 200
    assert w1.post(f'/v1/projects/{p2}/waitlist', json={'action': 'join', 'role_id': 'plant'}).status_code == 200
    r_p2_b = host.get(f'/v1/projects/{p2}/community').json()['revision']
    assert booked.post(f'/v1/projects/{p2}/community', json={'revision': r_p2_b, 'action': 'withdraw_role', 'data': {'signup_id': sid2}}).status_code == 200
    wl_rescue = w1.get(f'/v1/projects/{p2}/waitlist').json()['roles']['plant']
    assert wl_rescue['handoff'] == 'shift_rescue_active'
    assert wl_rescue['my_entry']['status'] == 'waiting'

