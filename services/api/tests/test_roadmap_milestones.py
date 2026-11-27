"""End-to-end verification of Milestones 1, 2, 3, 4a, 4b, 5, and 6 from the November 20 product roadmap."""
import copy
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.db import Contribution, Project, ResourceOrganization, SessionLocal
from app.main import app, limits

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _register_and_profile(name: str, city: str, skills: list[str], *, opt_in: bool = True, capacity: int = 480):
    limits.clear()
    c = TestClient(app)
    email = f'{name.lower().replace(" ", "-")}-{uuid4().hex[:8]}@roadmap.test'
    pw = 'Roadmap!2026Password'
    r = c.post('/v1/auth/register', json={
        'name': name, 'email': email, 'password': pw, 'confirmation_password': pw,
    })
    assert r.status_code == 200, r.text
    prof = c.get('/v1/profile').json()
    prof.update(
        city=city, region='California', country='United States',
        skills=skills, matching_opt_in=opt_in, matching_available=True,
        matching_capacity_minutes=capacity, onboarding_completed=True, onboarding_step=3,
    )
    assert c.post('/v1/profile', json=prof).status_code == 200
    return c, r.json()


def _verify_org(owner_id: str, org_name: str, kind: str = 'Library'):
    with SessionLocal() as db:
        if not db.get(ResourceOrganization, owner_id):
            db.add(ResourceOrganization(
                owner_id=owner_id, name=org_name, kind=kind,
                website='', verified_at=datetime.now(timezone.utc).isoformat(),
            ))
            db.commit()


def _act(client: TestClient, pid: str, action: str, **data):
    rev = client.get(f'/v1/projects/{pid}/community').json()['revision']
    return client.post(f'/v1/projects/{pid}/community', json={'revision': rev, 'action': action, 'data': data})


def test_m1_reproducible_program_rehearsal_script(monkeypatch):
    from scripts.hosted_program_rehearsal import run_rehearsal

    monkeypatch.setenv('AUTH_MODE', 'local')
    report = run_rehearsal()
    assert report['status'] == 'pass'
    assert report['checks']['two_authenticated_sessions'] is True
    assert report['checks']['fill_release_last_place'] is True
    assert report['checks']['replacement_confirmed_and_verified'] is True
    assert report['checks']['concurrent_final_seat_codes'] == [200, 409]


def test_m2_practical_fit_discovery_question_and_duplicate():
    tag = uuid4().hex[:8]
    town = f'M2Town-{tag}'
    host, _ = _register_and_profile('M2 Host', town, ['Coordination'])
    vol, _ = _register_and_profile('M2 Student', town, ['Tutoring'])

    start = datetime.now(timezone.utc) + timedelta(days=3)
    end = start + timedelta(minutes=45)
    p1 = host.post('/v1/community', json={
        'title': f'Library 45m Reading Helper {tag}',
        'goal': 'Read one-on-one with neighborhood elementary students after school.',
        'category': 'Education',
        'visibility': 'public',
        'starts_at': start.isoformat(),
        'ends_at': end.isoformat(),
        'timezone': 'America/Los_Angeles',
        'location': {'venue': 'Town Library', 'city': town, 'region': 'California', 'country': 'United States'},
        'roles': [{
            'id': 'read',
            'title': 'Reading buddy',
            'description': 'Read picture books together at a quiet table.',
            'slots': 1,
            'minutes': 45,
            'skills': [],
            'commitment_type': 'one_off',
            'participation_mode': 'onsite',
            'physical_tasks': 'Seated work',
            'venue_access': 'Step-free entrance',
            'transit_notes': 'Bus Route 12 stops across the street',
            'equipment_provided': 'All books provided',
            'expense_policy': 'no_cost',
            'expense_note': 'Free parking and zero fees',
        }],
        'supplies': [],
    }).json()

    p2 = host.post('/v1/community', json={
        'title': f'Heavy Park Moving Shift {tag}',
        'goal': 'Help carry wooden benches into storage across the neighborhood park.',
        'category': 'Neighborhood',
        'visibility': 'public',
        'starts_at': start.isoformat(),
        'ends_at': (start + timedelta(hours=3)).isoformat(),
        'timezone': 'America/Los_Angeles',
        'location': {'venue': 'South Park', 'city': town, 'region': 'California', 'country': 'United States'},
        'roles': [{
            'id': 'move',
            'title': 'Bench mover',
            'description': 'Heavy lifting for three hours.',
            'slots': 2,
            'minutes': 180,
            'skills': [],
        }],
        'supplies': [],
    }).json()

    filtered = vol.get(
        f'/v1/discover?locality={town}&max_minutes=45&commitment=one_off&transit_accessible=true&no_cost=true&step_free=true'
    ).json()
    assert [row['id'] for row in filtered] == [p1['id']]
    assert filtered[0]['best_fit_role_id'] == 'read'
    assert 'No cost' in filtered[0]['fit_reasons'] and 'Transit notes listed' in filtered[0]['fit_reasons']

    # Unknown details on p2 invite an inline private question without exposing private meeting info
    all_town = vol.get(f'/v1/discover?locality={town}').json()
    p2_card = next(row for row in all_town if row['id'] == p2['id'])
    assert 'transit options' in p2_card['unknown_details'] and 'venue access' in p2_card['unknown_details']

    qres = vol.post(f'/v1/projects/{p2["id"]}/question', json={
        'role_id': 'move',
        'question': 'Does a city bus stop near the park entrance and are gloves supplied?',
    })
    assert qres.status_code == 200
    assert 'Question about Bench mover' in [m['subject'] for m in host.get('/v1/inbox').json()]

    # Duplicating p1 preserves practical-fit fields while making it a clean private undated draft
    dup = host.post(f'/v1/projects/{p1["id"]}/duplicate', json={}).json()
    assert dup['visibility'] == 'private' and dup['starts_at'] is None
    dup_detail = host.get(f'/v1/projects/{dup["id"]}/community').json()
    role0 = dup_detail['roles'][0]
    assert role0['commitment_type'] == 'one_off' and role0['transit_notes'] == 'Bus Route 12 stops across the street'
    assert role0['expense_policy'] == 'no_cost' and role0['venue_access'] == 'Step-free entrance'


def test_m3_org_intake_reuse_version_renewal_and_revocation():
    tag = uuid4().hex[:8]
    town = f'M3Town-{tag}'
    org, org_user = _register_and_profile('Library Lead', town, ['Coordination'])
    vol, vol_user = _register_and_profile('Returning Reader', town, ['Tutoring'])
    _verify_org(org_user['id'], 'Claremont Library', 'Library')

    tpl_res = org.post('/v1/organizations/me/intake-templates', json={
        'title': 'Reading Helper Orientation',
        'role_scope': 'reading-helper',
        'orientation_material': 'Read our child-safety guide and table return steps before your first reading session.',
        'questions': [{'id': 'q1', 'prompt': 'Have you assisted younger readers before?', 'required': True}],
        'completion_check': 'I read the library safety guide and agree to follow check-in steps.',
        'linked_skills': ['Tutoring'],
        'renewal_days': 180,
    })
    assert tpl_res.status_code == 200, tpl_res.text
    tpl_id = tpl_res.json()['template']['id']

    start1 = datetime.now(timezone.utc) + timedelta(days=3)
    start2 = datetime.now(timezone.utc) + timedelta(days=10)
    def make_session(title: str, start: datetime):
        return org.post('/v1/community', json={
            'title': title,
            'goal': 'Paired elementary student reading practice after school.',
            'category': 'Education',
            'visibility': 'public',
            'starts_at': start.isoformat(),
            'ends_at': (start + timedelta(hours=1)).isoformat(),
            'timezone': 'America/Los_Angeles',
            'location': {'venue': 'Library Wing', 'city': town, 'region': 'California', 'country': 'United States'},
            'roles': [{
                'id': 'reader', 'title': 'Reading buddy', 'description': 'Read with students.',
                'slots': 2, 'minutes': 45, 'skills': [], 'intake_template_id': tpl_id,
            }],
            'supplies': [],
        }).json()

    s1 = make_session(f'Reading Session 1 {tag}', start1)
    s2 = make_session(f'Reading Session 2 {tag}', start2)

    assert _act(vol, s1['id'], 'request_role', role_id='reader').status_code == 200
    sg1 = org.get(f'/v1/projects/{s1["id"]}/community').json()['host']['role_signups'][0]['id']
    # Cannot confirm before completing & approving orientation
    assert _act(org, s1['id'], 'confirm_role', signup_id=sg1).status_code == 409

    # Submit intake with reuse & skill evidence consent
    sub = vol.post(f'/v1/projects/{s1["id"]}/roles/reader/intake', json={
        'answers': {'q1': 'Yes, I tutored second graders last semester.'},
        'completion_checked': True,
        'consent_to_reuse': True,
        'consent_skill_evidence': True,
    })
    assert sub.status_code == 200 and sub.json()['qualification_status'] == 'pending'

    q_items = org.get(f'/v1/projects/{s1["id"]}/intake-queue').json()['items']
    assert len(q_items) == 1 and q_items[0]['answers'][0]['answer'].startswith('Yes, I tutored')
    record_id = q_items[0]['record_id']

    rev = org.post(f'/v1/organizations/intake-records/{record_id}/review', json={'decision': 'approve'})
    assert rev.status_code == 200 and rev.json()['status'] == 'approved'
    assert _act(org, s1['id'], 'confirm_role', signup_id=sg1).status_code == 200

    # Session 2 reuses the approved orientation without repeat steps
    s2_intake = vol.get(f'/v1/projects/{s2["id"]}/roles/reader/intake').json()
    assert s2_intake['qualification_status'] == 'valid' and s2_intake['reused'] is True
    assert _act(vol, s2['id'], 'request_role', role_id='reader').status_code == 200
    sg2 = org.get(f'/v1/projects/{s2["id"]}/community').json()['host']['role_signups'][0]['id']
    assert _act(org, s2['id'], 'confirm_role', signup_id=sg2).status_code == 200

    # Materially revising template (v1 -> v2) triggers visible renewal requirement
    upd = org.post('/v1/organizations/me/intake-templates', json={
        'template_id': tpl_id,
        'title': 'Reading Helper Orientation',
        'role_scope': 'reading-helper',
        'orientation_material': 'Updated emergency exit protocol added in version 2.',
        'questions': [{'id': 'q1', 'prompt': 'Have you assisted younger readers before?', 'required': True}],
        'completion_check': 'I read the updated v2 safety protocol.',
        'linked_skills': ['Tutoring'],
        'renewal_days': 180,
        'material_revision': True,
    })
    assert upd.status_code == 200 and upd.json()['template']['version'] == 2
    assert vol.get(f'/v1/projects/{s2["id"]}/roles/reader/intake').json()['qualification_status'] == 'needs_renewal'

    # Volunteer revoking immediately closes staff access & cascades OrganizationSkillEvidence revocation
    assert len(vol.get('/v1/skill-evidence').json()['items']) == 1
    assert vol.post(f'/v1/organizations/intake-records/{record_id}/revoke', json={}).status_code == 200
    q_after = org.get(f'/v1/projects/{s1["id"]}/intake-queue').json()['items']
    assert q_after[0]['qualification_status'] == 'revoked' and q_after[0]['answers'] == []
    assert org.get('/v1/organizations/me/intake-templates').json()['records'] == []
    assert vol.get('/v1/skill-evidence').json()['items'] == []


def test_m4a_arrival_station_concurrent_race_and_privacy():
    tag = uuid4().hex[:8]
    town = f'M4ATown-{tag}'
    host, host_user = _register_and_profile('M4A Host', town, ['Coordination'])
    vol, _ = _register_and_profile('M4A Helper', town, [])
    helper, helper_user = _register_and_profile('Arrival Delegate', town, [])
    _verify_org(host_user['id'], 'Civic Desk Org', 'Community group')
    assert helper.post('/v1/profile', json={**helper.get('/v1/profile').json(), 'public_profile': True}).status_code == 200
    assert host.post(f"/v1/members/{helper_user['id']}/connection", json={'action': 'request'}).status_code == 200
    assert helper.post(f"/v1/members/{host_user['id']}/connection", json={'action': 'accept'}).status_code == 200

    start = datetime.now(timezone.utc) - timedelta(minutes=5)
    end = start + timedelta(hours=2)
    ev = host.post('/v1/community', json={
        'title': f'Shared Tablet Arrival {tag}',
        'goal': 'Run the check-in desk and handle a limited final walk-in spot.',
        'category': 'Neighborhood',
        'visibility': 'public',
        'starts_at': start.isoformat(),
        'ends_at': end.isoformat(),
        'timezone': 'America/Los_Angeles',
        'location': {'venue': 'Civic Desk', 'city': town, 'region': 'California', 'country': 'United States'},
        'roles': [
            {'id': 'reg', 'title': 'Registered table', 'description': 'Welcome arrivals.', 'slots': 1, 'minutes': 60, 'skills': []},
            {'id': 'walk', 'title': 'Walk-in slot', 'description': 'Extra onsite helper.', 'slots': 1, 'minutes': 60, 'skills': []},
        ],
        'supplies': [],
    }).json()
    pid = ev['id']

    # Delegate check_in staff role with recipient consent
    staff_rev = host.get(f'/v1/projects/{pid}/community').json()['revision']
    inv_res = host.post(f'/v1/projects/{pid}/staff', json={
        'revision': staff_rev, 'action': 'invite', 'user_id': helper_user['id'], 'role': 'check_in', 'request_key': str(uuid4()),
    })
    assert inv_res.status_code == 200, inv_res.text
    acc_rev = host.get(f'/v1/projects/{pid}/community').json()['revision']
    assert helper.post(f'/v1/projects/{pid}/staff', json={
        'revision': acc_rev, 'action': 'accept', 'invitation_id': inv_res.json()['invitation_id'], 'consent': True, 'request_key': str(uuid4()),
    }).status_code == 200

    # Confirm volunteer -> volunteer sees private_code in /me/applications, NOT in host /service roster
    assert _act(vol, pid, 'request_role', role_id='reg').status_code == 200
    sg = host.get(f'/v1/projects/{pid}/community').json()['host']['role_signups'][0]['id']
    assert _act(org := host, pid, 'confirm_role', signup_id=sg).status_code == 200
    assert 'private_code' not in host.get(f'/v1/projects/{pid}/service').text
    assert 'private_code' not in host.get(f'/v1/projects/{pid}/community').text
    apps = vol.get('/v1/me/applications').json()
    pcode = apps['confirmed_roles'][0]['private_code']
    assert pcode.startswith('V-')

    # Delegated check-in helper launches Arrival Station with zero volunteer PII
    station = helper.post(f'/v1/projects/{pid}/arrival-station/start', json={})
    assert station.status_code == 200 and 'M4A Helper' not in station.text and 'private_code' not in station.text
    chk = helper.post(f'/v1/projects/{pid}/arrival-station/checkin', json={'private_code': pcode})
    assert chk.status_code == 200 and chk.json()['mode'] == 'checked_in'
    # Arrival alone awards zero verified minutes
    assert vol.get('/v1/impact').json()['minutes'] == 0

    # Concurrent devices competing for the single walk-in spot strictly yield one confirmed and one 409
    def attempt_walkin(client: TestClient, label: str):
        return client.post(f'/v1/projects/{pid}/arrival-station/walkin', json={
            'role_id': 'walk', 'name': label, 'join_waitlist_if_full': False, 'request_key': str(uuid4()),
        })

    with ThreadPoolExecutor(max_workers=2) as pool:
        r1 = pool.submit(attempt_walkin, org, 'Walkin Alpha')
        r2 = pool.submit(attempt_walkin, helper, 'Walkin Beta')
        statuses = sorted([r1.result().status_code, r2.result().status_code])
    assert statuses == [200, 409]

    # When waitlist opt-in is true on full role, walk-in enters waitlist cleanly
    wl = org.post(f'/v1/projects/{pid}/arrival-station/walkin', json={
        'role_id': 'walk', 'name': 'Walkin Waitlist', 'join_waitlist_if_full': True, 'request_key': str(uuid4()),
    })
    assert wl.status_code == 200 and wl.json()['mode'] == 'waitlisted'


def test_m4b_outside_service_overlap_idempotent_verification_and_dispute():
    tag = uuid4().hex[:8]
    town = f'M4BTown-{tag}'
    reviewer, rev_user = _register_and_profile('Outside Reviewer', town, ['Coordination'])
    vol, vol_user = _register_and_profile('Outside Student', town, [])
    _verify_org(rev_user['id'], 'Youth Literacy Group', 'Community group')

    # Scheduled confirmed event from 19:00 to 20:00 UTC yesterday (initially created in future to sign up, then placed yesterday)
    yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).date()
    ev_start = datetime(yesterday.year, yesterday.month, yesterday.day, 19, 0, tzinfo=timezone.utc)
    future_start = datetime.now(timezone.utc) + timedelta(hours=1)
    ev = reviewer.post('/v1/community', json={
        'title': f'Scheduled Shift {tag}',
        'goal': 'Confirmed shift yesterday afternoon at library desk.',
        'category': 'Education',
        'visibility': 'public',
        'starts_at': future_start.isoformat(),
        'ends_at': (future_start + timedelta(hours=1)).isoformat(),
        'timezone': 'UTC',
        'location': {'venue': 'Hall', 'city': town, 'region': 'California', 'country': 'United States'},
        'roles': [{'id': 'help', 'title': 'Desk help', 'description': 'Check in visitors.', 'slots': 1, 'minutes': 60, 'skills': []}],
        'supplies': [],
    }).json()
    assert _act(vol, ev['id'], 'request_role', role_id='help').status_code == 200
    sg = reviewer.get(f'/v1/projects/{ev["id"]}/community').json()['host']['role_signups'][0]['id']
    assert _act(reviewer, ev['id'], 'confirm_role', signup_id=sg).status_code == 200
    with SessionLocal() as db:
        proj = db.get(Project, ev['id'])
        st = copy.deepcopy(proj.state)
        st['starts_at'] = ev_start.isoformat()
        st['ends_at'] = (ev_start + timedelta(hours=1)).isoformat()
        proj.state = st
        proj.revision += 1
        db.commit()

    # Overlapping outside claim (19:15..20:15 UTC) is rejected
    overlap = vol.post('/v1/outside-service/claims', json={
        'organization_id': rev_user['id'],
        'activity_title': 'Book shelf audit',
        'description': 'Organized reference manuals on site.',
        'service_date': yesterday.isoformat(),
        'start_time': '19:15',
        'timezone': 'UTC',
        'minutes': 60,
        'request_key': str(uuid4()),
    })
    assert overlap.status_code == 409

    # Non-overlapping morning claim (09:00..10:00 UTC) succeeds
    sub = vol.post('/v1/outside-service/claims', json={
        'organization_id': rev_user['id'],
        'activity_title': 'Flyer distribution',
        'description': 'Handed out literacy workshop flyers at community board.',
        'service_date': yesterday.isoformat(),
        'start_time': '09:00',
        'timezone': 'UTC',
        'minutes': 60,
        'request_key': str(uuid4()),
    })
    assert sub.status_code == 200, sub.text
    claim_id = sub.json()['claim']['id']

    # Duplicate claim on same date/org/title fails
    dup = vol.post('/v1/outside-service/claims', json={
        'organization_id': rev_user['id'],
        'activity_title': 'Flyer distribution',
        'description': 'Handed out flyers again.',
        'service_date': yesterday.isoformat(),
        'start_time': '11:00',
        'timezone': 'UTC',
        'minutes': 30,
        'request_key': str(uuid4()),
    })
    assert dup.status_code == 409

    # Retrying verification with same request_key emits strictly ONE Contribution ledger row
    review_key = str(uuid4())
    for expected_replay in (False, True):
        r = reviewer.post(f'/v1/outside-service/claims/{claim_id}/review', json={
            'decision': 'verify', 'reason': 'Verified by coordinator', 'request_key': review_key,
        })
        assert r.status_code == 200 and r.json()['replayed'] is expected_replay
    assert reviewer.post(f'/v1/outside-service/claims/{claim_id}/review', json={
        'decision': 'verify', 'reason': 'Second key should fail', 'request_key': str(uuid4()),
    }).status_code == 409

    with SessionLocal() as db:
        cnt = db.scalar(select(func.count()).select_from(Contribution).where(Contribution.source_key == f'outside:{claim_id}'))
        assert cnt == 1

    passport = vol.get('/v1/me/service').json()
    assert passport['verified_minutes'] == 60
    assert passport['records'][0]['kind'] == 'outside'
    assert 'Flyer distribution' in vol.get('/v1/me/service.csv').text

    # Dispute zeroes verified time; reviewer correction restores updated minutes
    assert vol.post(f'/v1/outside-service/claims/{claim_id}/dispute', json={'reason': 'Duration was actually 75 minutes.'}).status_code == 200
    assert vol.get('/v1/me/service').json()['verified_minutes'] == 0
    assert reviewer.post(f'/v1/outside-service/claims/{claim_id}/correct', json={'minutes': 75, 'reason': 'Updated to 75m after check.'}).status_code == 200
    assert vol.get('/v1/me/service').json()['verified_minutes'] == 75


def test_m5_program_recovery_comparison_decline_and_competing_conflict():
    tag = uuid4().hex[:8]
    town = f'M5Town-{tag}'
    org, _ = _register_and_profile('Program Coord', town, ['Coordination'])
    va, ua = _register_and_profile('Dual Volunteer A', town, ['Transportation', 'Logistics'])
    vb, ub = _register_and_profile('Packer Volunteer B', town, ['Logistics'])
    vc, uc = _register_and_profile('Busy Volunteer C', town, ['Transportation', 'Logistics'])

    start = datetime.now(timezone.utc) + timedelta(days=4)
    end = start + timedelta(hours=1)
    # Lock VC into an overlapping accepted role elsewhere
    other_org, _ = _register_and_profile('Other Host', town, ['Coordination'])
    conflict_ev = other_org.post('/v1/community', json={
        'title': f'Simultaneous Conflict {tag}',
        'goal': 'Volunteer C already accepted this shift.',
        'category': 'Neighborhood', 'visibility': 'public',
        'starts_at': start.isoformat(), 'ends_at': end.isoformat(), 'timezone': 'UTC',
        'location': {'venue': 'East Hall', 'city': town, 'region': 'California', 'country': 'United States'},
        'roles': [{'id': 'c', 'title': 'Helper', 'description': 'Assist.', 'slots': 1, 'minutes': 60, 'skills': []}],
        'supplies': [],
    }).json()
    assert _act(vc, conflict_ev['id'], 'request_role', role_id='c').status_code == 200
    csg = other_org.get(f'/v1/projects/{conflict_ev["id"]}/community').json()['host']['role_signups'][0]['id']
    assert _act(other_org, conflict_ev['id'], 'confirm_role', signup_id=csg).status_code == 200

    b1 = org.post('/v1/community', json={
        'title': f'North Branch Drive {tag}',
        'goal': 'Deliver books to North Branch.',
        'category': 'Education', 'visibility': 'public',
        'starts_at': start.isoformat(), 'ends_at': end.isoformat(), 'timezone': 'UTC',
        'location': {'venue': 'North Branch', 'city': town, 'region': 'California', 'country': 'United States'},
        'roles': [{'id': 'drv', 'title': 'Driver', 'description': 'Drive crate van.', 'slots': 1, 'minutes': 60, 'skills': ['Transportation']}],
        'supplies': [],
    }).json()
    b2 = org.post('/v1/community', json={
        'title': f'South Branch Pack {tag}',
        'goal': 'Pack crates at South Branch.',
        'category': 'Education', 'visibility': 'public',
        'starts_at': start.isoformat(), 'ends_at': end.isoformat(), 'timezone': 'UTC',
        'location': {'venue': 'South Branch', 'city': town, 'region': 'California', 'country': 'United States'},
        'roles': [{'id': 'pck', 'title': 'Packer', 'description': 'Sort & label.', 'slots': 1, 'minutes': 60, 'skills': ['Logistics']}],
        'supplies': [],
    }).json()

    prev1 = org.post('/v1/organizer/program-recovery/preview', json={
        'project_ids': [b1['id'], b2['id']], 'travel_buffer_minutes': 30, 'max_contacts_per_volunteer': 1,
    })
    assert prev1.status_code == 200, prev1.text
    data1 = prev1.json()
    max_plan = next(p for p in data1['plans'] if p['id'] == 'max_coverage')
    assert max_plan['total_covered'] == 2
    by_role = {pr['role_id']: pr['user_id'] for pr in max_plan['proposals']}
    assert by_role == {'drv': ua['id'], 'pck': ub['id']}  # A drives so B packs; C never assigned over accepted shift!

    # Second concurrent preview supersedes first preview -> approving stale preview1 fails cleanly with 409!
    prev2 = org.post('/v1/organizer/program-recovery/preview', json={
        'project_ids': [b1['id'], b2['id']], 'travel_buffer_minutes': 30, 'max_contacts_per_volunteer': 1,
    }).json()
    stale_app = org.post('/v1/organizer/program-recovery/approve', json={
        'anchor_project_id': data1['anchor_project_id'], 'run_id': data1['run_id'],
        'plan_id': 'max_coverage', 'expected_revisions': data1['revisions'],
    })
    assert stale_app.status_code == 409

    ok_app = org.post('/v1/organizer/program-recovery/approve', json={
        'anchor_project_id': prev2['anchor_project_id'], 'run_id': prev2['run_id'],
        'plan_id': 'max_coverage', 'expected_revisions': prev2['revisions'],
    })
    assert ok_app.status_code == 200 and ok_app.json()['sent_count'] == 2

    # When Packer Volunteer B declines South Branch, subsequent preview leaves South Branch unfilled with explanation
    b_inv_id = next(
        row['id'] for row in org.get(f'/v1/projects/{b2["id"]}/community').json()['host']['role_invitations']
    )
    assert _act(vb, b2['id'], 'decline_role_invite', invitation_id=b_inv_id).status_code == 200
    prev3 = org.post('/v1/organizer/program-recovery/preview', json={
        'project_ids': [b1['id'], b2['id']], 'travel_buffer_minutes': 30, 'max_contacts_per_volunteer': 1,
    }).json()
    p3_max = next(p for p in prev3['plans'] if p['id'] == 'max_coverage')
    assert len(p3_max['uncovered']) == 1 and p3_max['uncovered'][0]['role_id'] == 'pck'


def test_m6_result_card_run_again_scaling_and_correction_review_flag():
    tag = uuid4().hex[:8]
    town = f'M6Town-{tag}'
    host, host_user = _register_and_profile('M6 Organizer', town, ['Coordination'])
    vol, _ = _register_and_profile('M6 Helper', town, ['Logistics'])
    donor, _ = _register_and_profile('M6 Donor', town, [])
    club2, _ = _register_and_profile('M6 Club Two', town, ['Coordination'])
    _verify_org(host_user['id'], 'Town School Pantry', 'Pantry')

    start = datetime.now(timezone.utc) - timedelta(hours=3)
    end = datetime.now(timezone.utc) + timedelta(hours=2)
    ev = host.post('/v1/community', json={
        'title': f'Five-Kit Library Drive {tag}',
        'goal': 'Pack 5 homework kits with notebooks and pencils for families.',
        'category': 'Education',
        'visibility': 'public',
        'starts_at': start.isoformat(),
        'ends_at': end.isoformat(),
        'timezone': 'UTC',
        'location': {'venue': 'School Library', 'city': town, 'region': 'California', 'country': 'United States'},
        'roles': [{'id': 'pack', 'title': 'Kit packer', 'description': 'Pack homework kits.', 'slots': 1, 'minutes': 60, 'skills': []}],
        'supplies': [
            {'id': 'nb', 'title': 'Notebooks', 'description': 'Wide ruled', 'kind': 'donate', 'quantity': 10, 'unit': 'notebooks', 'item_category': 'School supplies'},
            {'id': 'pn', 'title': 'Pencils', 'description': 'Box of 10', 'kind': 'donate', 'quantity': 5, 'unit': 'boxes', 'item_category': 'School supplies'},
        ],
    }).json()
    pid = ev['id']

    # Setup 5-kit recipe, receive 6 notebooks (limits to 3 kits) + 5 boxes pencils
    assert _act(host, pid, 'set_kit_recipe', title='Homework kit', target=5, packing_role_id='pack',
                parts=[{'supply_id': 'nb', 'per_kit': 2}, {'supply_id': 'pn', 'per_kit': 1}]).status_code == 200
    assert _act(vol, pid, 'request_role', role_id='pack').status_code == 200
    sg = host.get(f'/v1/projects/{pid}/community').json()['host']['role_signups'][0]['id']
    assert _act(host, pid, 'confirm_role', signup_id=sg).status_code == 200
    assert _act(host, pid, 'attendance', signup_id=sg, minutes=60).status_code == 200

    assert _act(donor, pid, 'pledge', supply_id='nb', quantity=6).status_code == 200
    assert _act(donor, pid, 'pledge', supply_id='pn', quantity=5).status_code == 200
    pledges = host.get(f'/v1/projects/{pid}/community').json()['host']['supply_pledges']
    for pl in pledges:
        assert _act(host, pid, 'fulfill', pledge_id=pl['id'], quantity=pl['quantity']).status_code == 200
    assert _act(host, pid, 'reserve_kits', quantity=3).status_code == 200
    alloc_id = host.get(f'/v1/projects/{pid}/community').json()['host']['kits']['allocations'][0]['id']
    assert _act(host, pid, 'verify_kit_build', allocation_id=alloc_id, assembled=3, checked_complete=True).status_code == 200

    # Record outcome review & publish public result card
    rev = host.get(f'/v1/projects/{pid}/community').json()['revision']
    assert host.post(f'/v1/projects/{pid}/outcome', json={
        'revision': rev, 'decision': 'partial',
        'explanation': 'Three of five kits checked; notebooks limited kit count.', 'publish_explanation': True, 'request_key': str(uuid4()),
    }).status_code == 200
    rev2 = host.get(f'/v1/projects/{pid}/community').json()['revision']
    pub = host.post(f'/v1/projects/{pid}/result-card', json={
        'revision': rev2, 'headline': f'3 of 5 kits delivered ({tag})',
        'partner_comment': 'Library desk confirmed three bundles distributed.', 'allow_rerun': True, 'request_key': str(uuid4()),
    })
    assert pub.status_code == 200, pub.text
    card = pub.json()['card']
    assert card['checked_outputs']['kits_completed'] == 3 and 'Notebooks' in card['limiting_component'] and card['needs_review'] is False
    guest = TestClient(app)
    story_url = f'/v1/impact-stories/{pid}'
    story = guest.get(story_url)
    assert story.is_success and story.headers['cache-control'] == 'no-store'
    assert story.json()['checked_outputs']['kits_completed'] == 3
    assert not {'partner_comment','original_need','offered_vs_received','evidence_hash','organization_name'} & story.json().keys()
    unpublish_url = f'/v1/projects/{pid}/result-card/unpublish'
    assert club2.post(unpublish_url, json={'revision': pub.json()['revision']}).status_code == 403

    # Club 2 calls "Run this again" scaling 5 -> 10 kits cleanly with zero people, zero stock, zero hours
    rerun = club2.post(f'/v1/projects/{pid}/run-again', json={'title': f'Ten-Kit Drive {tag}', 'target_kits': 10})
    assert rerun.status_code == 200, rerun.text
    new_id = rerun.json()['id']
    new_detail = club2.get(f'/v1/projects/{new_id}/community').json()
    assert new_detail['visibility'] == 'private'
    assert new_detail['kits']['target'] == 10 and new_detail['kits']['assembled'] == 0
    assert any(sup['title'] == 'Notebooks' and sup['quantity'] == 20 for sup in new_detail['supplies'])
    assert new_detail['host']['role_signups'] == [] and new_detail['host']['supply_pledges'] == []
    assert club2.get('/v1/impact').json()['minutes'] == 0 and 'Notebooks' in new_detail['inspired_by']['limiting_component']

    # Later correcting verified minutes on original drive automatically flags public result card as needs_review!
    roster = host.get(f'/v1/projects/{pid}/service').json()
    assert host.post(f'/v1/projects/{pid}/service', json={
        'revision': roster['revision'], 'action': 'correct',
        'data': {'signup_id': sg, 'minutes': 75, 'reason': 'Updated stay duration'}, 'request_key': str(uuid4()),
    }).status_code == 200
    updated_card = club2.get(f'/v1/projects/{pid}/result-card').json()['card']
    assert updated_card['needs_review'] is True
    assert guest.get(story_url).status_code == 404
    assert host.post(unpublish_url, json={'revision': pub.json()['revision']}).status_code == 409
    rev = host.get(f'/v1/projects/{pid}/community').json()['revision']
    assert host.post(unpublish_url, json={'revision': rev}).is_success
    assert host.get(f'/v1/projects/{pid}/result-card').json()['published'] is False


def test_fit_filter_excludes_upfront_expenses_and_recovery_respects_held_places():
    from app.community_domain import evaluate_practical_fit
    from app.program_recovery import _open_places

    now = datetime.now(timezone.utc)
    role = dict(id='read', slots=2, minutes=45, expense_policy='reimbursed')
    state = dict(roles=[role], role_signups=[{'role_id': 'read', 'status': 'requested'}],
                 waitlist={'read': {'queue': [{'status': 'offered', 'expires_at': (now + timedelta(minutes=5)).isoformat()}]}})
    assert not evaluate_practical_fit(state, no_cost=True)[0]
    assert _open_places(state, role, [], now) == 0
    assert _open_places(state, role, [], now + timedelta(minutes=6)) == 1
