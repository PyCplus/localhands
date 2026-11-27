"""M4 Community ideas -> accountable outcomes tests."""
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from fastapi.testclient import TestClient
from sqlalchemy import select
from app.main import app, limits
from app.db import SessionLocal, SocialNotice


def make_client(name, email):
    client = TestClient(app)
    res = client.post('/v1/auth/register', json={
        'name': name, 'email': email, 'password': 'm4-password-2026', 'confirmation_password': 'm4-password-2026',
    })
    assert res.status_code == 200, res.text
    prof = client.get('/v1/profile').json()
    prof.update(city='Claremont', region='California', country='United States',
                onboarding_completed=True, onboarding_step=3)
    assert client.post('/v1/profile', json=prof).status_code == 200
    return client, res.json()['id']


def test_m4_ideas_similarity_anti_inflation_follow_and_trail():
    limits.clear()
    tag = uuid4().hex[:8]
    city = f'M4Ville-{tag}'
    a, aid = make_client('Resident One', f'res1-{tag}@m4.test')
    b, bid = make_client('Resident Two', f'res2-{tag}@m4.test')
    follower, fid = make_client('Resident Follower', f'follow-{tag}@m4.test')
    for client_obj in (a, b, follower):
        prof = client_obj.get('/v1/profile').json()
        prof.update(city=city, region='California', country='United States')
        assert client_obj.post('/v1/profile', json=prof).status_code == 200

    # Resident One submits three ideas, including shaded benches
    r1 = a.post('/v1/ideas/ballot', json={
        'location': {'city': city, 'region': 'California', 'country': 'United States'},
        'answers': [
            {'title': 'Add shaded park benches', 'note': 'Near the south playground'},
            {'title': 'Fix library bike racks', 'note': ''},
            {'title': 'Community tool lending day', 'note': ''},
        ],
    })
    assert r1.status_code == 200, r1.text

    # Resident One revises own wording / re-ranks using same idea_id -> distinct_participants stays 1
    board1 = a.get('/v1/ideas', params={'city': city, 'region': 'California', 'country': 'United States'}).json()
    benches = next(x for x in board1['ideas'] if 'shaded park benches' in x['title'].lower())
    assert benches['distinct_participants'] == 1

    # Similar idea query helps Resident Two find it without silently combining distinct needs
    sim = b.get('/v1/ideas/similar', params={
        'city': city, 'region': 'California', 'country': 'United States', 'q': 'shaded benches',
    }).json()
    assert any(m['id'] == benches['id'] for m in sim['matches'])

    # Resident Two joins existing idea, plus keeps their own separate distinct need
    r2 = b.post('/v1/ideas/ballot', json={
        'location': {'city': city, 'region': 'California', 'country': 'United States'},
        'answers': [
            {'idea_id': benches['id'], 'note': 'Great for seniors'},
            {'title': 'Extend weekend pool hours', 'note': ''},
            {'title': 'Repair library stairs', 'note': ''},
        ],
    })
    assert r2.status_code == 200, r2.text

    board2 = b.get('/v1/ideas', params={'city': city, 'region': 'California', 'country': 'United States'}).json()
    benches2 = next(x for x in board2['ideas'] if x['id'] == benches['id'])
    assert benches2['distinct_participants'] == 2
    assert f'{city}, California, United States' in benches2['scope']
    assert any(t['id'] == benches['id'] and t['distinct_participants'] == 2 for t in board2['recurring_themes'])

    # Resident One organizes around the idea
    org_res = a.post(f"/v1/ideas/{benches['id']}/organize", json={})
    assert org_res.status_code == 200, org_res.text
    priority_id = org_res.json()['priority_id']

    # Follower deliberately follows updates WITHOUT offering time/supplies/organizing
    sup = follower.post(f'/v1/priorities/{priority_id}/support', json={'kinds': [], 'notify': True})
    assert sup.status_code == 200, sup.text
    pdata = sup.json()
    assert pdata['supporters'] == 0
    assert pdata['followers'] == 1
    assert pdata['my_notify'] is True

    # Ideas, votes, and following earn zero verified impact credit
    assert follower.get('/v1/impact').json()['community_points'] == 0
    assert b.get('/v1/impact').json()['community_points'] == 0

    # Create a public event linked to the priority (already started, still accepting help)
    start = datetime.now(timezone.utc) - timedelta(minutes=25)
    end = start + timedelta(hours=2)
    ev = a.post('/v1/community', json={
        'title': 'Park Bench Install Day',
        'goal': 'Install shaded benches along the south park playground path.',
        'category': 'Neighborhood',
        'visibility': 'public',
        'priority_id': priority_id,
        'priority_revision': pdata['revision'],
        'starts_at': start.isoformat(),
        'ends_at': end.isoformat(),
        'timezone': 'America/Los_Angeles',
        'location': {'venue': 'South Park', 'city': city, 'region': 'California', 'country': 'United States'},
        'roles': [{'id': 'bench', 'title': 'Bench helper', 'description': 'Help assemble benches.', 'slots': 1, 'minutes': 60, 'skills': []}],
        'supplies': [{'id': 'bolt', 'title': 'Anchor bolts', 'kind': 'donate', 'quantity': 2, 'unit': 'boxes'}],
    })
    assert ev.status_code == 200, ev.text
    pid = ev.json()['id']

    # Follower received SocialNotice for priority opening
    with SessionLocal() as db:
        notice = db.scalar(select(SocialNotice).where(SocialNotice.recipient_id == fid, SocialNotice.kind == 'priority_opened'))
        assert notice is not None

    # Resident Two applies, Host confirms, verifies 60 mins; close/reopen updates trail
    assert b.post(f'/v1/projects/{pid}/community', json={'revision': 0, 'action': 'request_role', 'data': {'role_id': 'bench'}}).status_code == 200
    host_view = a.get(f'/v1/projects/{pid}/community').json()
    sid = host_view['host']['role_signups'][0]['id']
    assert a.post(f'/v1/projects/{pid}/community', json={'revision': host_view['revision'], 'action': 'confirm_role', 'data': {'signup_id': sid}}).status_code == 200
    rev2 = a.get(f'/v1/projects/{pid}/community').json()['revision']
    assert a.post(f'/v1/projects/{pid}/community', json={'revision': rev2, 'action': 'attendance', 'data': {'signup_id': sid, 'minutes': 60}}).status_code == 200

    # Check trail before outcome: verified_activity shows 1 contributor & 60 minutes, separate from empty host_outcome
    trail1 = follower.get(f'/v1/priorities/{priority_id}').json()['trail']
    assert trail1['idea']['distinct_participants'] == 2
    assert trail1['idea']['followers'] == 1
    assert trail1['organizer_response']['responded'] is True
    assert trail1['verified_activity']['verified_participants'] == 1
    assert trail1['verified_activity']['verified_minutes'] == 60
    assert trail1['host_outcome']['completed'] is False
    assert trail1['unresolved_needs']['open_supply_units'] == 2

    # Unverified promise earns 0 supply points in trail
    assert follower.post(f'/v1/projects/{pid}/community', json={
        'revision': a.get(f'/v1/projects/{pid}/community').json()['revision'],
        'action': 'pledge', 'data': {'supply_id': 'bolt', 'quantity': 1},
    }).status_code == 200
    trail2 = follower.get(f'/v1/priorities/{priority_id}').json()['trail']
    assert trail2['verified_activity']['verified_supply_points'] == 0
    assert trail2['unresolved_needs']['open_supply_units'] == 2

    # Organizer posts priority outcome; reopen test on project also reflected
    out_rev = follower.get(f'/v1/priorities/{priority_id}').json()['revision']
    out = a.post(f'/v1/priorities/{priority_id}/outcome', json={
        'revision': out_rev, 'project_id': pid, 'outcome': 'Shaded benches were installed along the playground.',
    })
    assert out.status_code == 200, out.text
    final_trail = out.json()['trail']
    assert final_trail['host_outcome']['completed'] is True
    assert 'Shaded benches were installed' in final_trail['host_outcome']['outcome']
    assert final_trail['verified_activity']['label'] != final_trail['host_outcome']['label']
