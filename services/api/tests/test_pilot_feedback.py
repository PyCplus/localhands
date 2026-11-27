"""M5 Pilot readiness & consented in-app feedback tests."""
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from fastapi.testclient import TestClient
from app.main import app, limits


def make_user(name, email):
    client = TestClient(app)
    res = client.post('/v1/auth/register', json={
        'name': name, 'email': email, 'password': 'm5-password-2026', 'confirmation_password': 'm5-password-2026',
    })
    assert res.status_code == 200, res.text
    prof = client.get('/v1/profile').json()
    prof.update(city='Claremont', region='California', country='United States',
                onboarding_completed=True, onboarding_step=3)
    assert client.post('/v1/profile', json=prof).status_code == 200
    return client, res.json()['id']


def test_m5_consented_anonymized_pilot_feedback():
    limits.clear()
    tag = uuid4().hex[:8]
    host, _ = make_user('Pilot Host', f'host-{tag}@m5.test')
    vol, vid = make_user('Pilot Helper SecretName', f'vol-{tag}@m5.test')
    outsider, _ = make_user('Pilot Bystander', f'out-{tag}@m5.test')

    start = datetime.now(timezone.utc) + timedelta(days=2)
    end = start + timedelta(hours=2)
    ev = host.post('/v1/community', json={
        'title': 'Library Book Sorting Pilot',
        'goal': 'Sort donated children books for weekend neighborhood pickup.',
        'category': 'Education',
        'visibility': 'public',
        'starts_at': start.isoformat(),
        'ends_at': end.isoformat(),
        'timezone': 'America/Los_Angeles',
        'location': {'venue': 'Claremont Library', 'city': 'Claremont', 'region': 'California', 'country': 'United States'},
        'roles': [{'id': 'sort', 'title': 'Sorter', 'description': 'Sort books by age.', 'slots': 2, 'minutes': 60, 'skills': []}],
    })
    assert ev.status_code == 200, ev.text
    pid = ev.json()['id']
    initial_rev = ev.json()['revision']

    # Outsider cannot read or submit feedback
    assert outsider.get(f'/v1/projects/{pid}/pilot-feedback').status_code == 403
    assert outsider.post(f'/v1/projects/{pid}/pilot-feedback', json={
        'clarity_rating': 4, 'consent_to_share_with_organizer': True,
    }).status_code == 403

    # Volunteer applies -> still denied until host confirms
    assert vol.post(f'/v1/projects/{pid}/community', json={
        'revision': initial_rev, 'action': 'request_role', 'data': {'role_id': 'sort'},
    }).status_code == 200
    assert vol.get(f'/v1/projects/{pid}/pilot-feedback').status_code == 403

    host_view = host.get(f'/v1/projects/{pid}/community').json()
    sid = host_view['host']['role_signups'][0]['id']
    assert host.post(f'/v1/projects/{pid}/community', json={
        'revision': host_view['revision'], 'action': 'confirm_role', 'data': {'signup_id': sid},
    }).status_code == 200
    confirmed_rev = host.get(f'/v1/projects/{pid}/community').json()['revision']

    # Unconsented feedback rejected with 422
    no_consent = vol.post(f'/v1/projects/{pid}/pilot-feedback', json={
        'clarity_rating': 5, 'consent_to_share_with_organizer': False,
    })
    assert no_consent.status_code == 422

    # Consented feedback accepted without altering project revision or awarding points
    good = vol.post(f'/v1/projects/{pid}/pilot-feedback', json={
        'clarity_rating': 4,
        'friction_point': 'Door sign was small',
        'improvement_suggestion': 'Add entrance note in Inbox',
        'consent_to_share_with_organizer': True,
        'allow_anonymized_summary': True,
    })
    assert good.status_code == 200, good.text
    assert host.get(f'/v1/projects/{pid}/community').json()['revision'] == confirmed_rev
    assert vol.get('/v1/impact').json()['community_points'] == 0

    # Volunteer updates own response -> count stays 1; cannot view organizer aggregate
    updated = vol.post(f'/v1/projects/{pid}/pilot-feedback', json={
        'clarity_rating': 5,
        'friction_point': 'Fixed sign location',
        'improvement_suggestion': 'Add entrance note in Inbox',
        'consent_to_share_with_organizer': True,
        'allow_anonymized_summary': False,
    })
    assert updated.status_code == 200
    assert updated.json()['aggregate'] is None

    # Organizer sees anonymized aggregate only (strip name, id, and non-summary text)
    host_fb = host.get(f'/v1/projects/{pid}/pilot-feedback')
    assert host_fb.status_code == 200
    agg = host_fb.json()['aggregate']
    assert agg['response_count'] == 1
    assert agg['avg_clarity_rating'] == 5.0
    assert agg['friction_points'] == []
    assert 'SecretName' not in host_fb.text
    assert vid not in host_fb.text
