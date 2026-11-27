from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi.testclient import TestClient

from test_api import account
from test_community import create, payload
from app.main import app
from app import main


def test_hosted_site_clears_legacy_sample_cookie_without_affecting_real_accounts(monkeypatch):
    sample = TestClient(app)
    assert sample.get('/v1/me').status_code == 401
    old_session = sample.post('/v1/auth/sample', json={})
    assert old_session.is_success
    assert old_session.json()['name'] == 'Alex Morgan'
    real, user = account('Alex Morgan')

    monkeypatch.setattr(main, 'HOSTED_SITE', True)
    assert sample.get('/v1/projects').status_code == 401
    visitor = sample.get('/v1/me')
    assert visitor.status_code == 401
    assert 'Max-Age=0' in visitor.headers['set-cookie']
    assert main.COOKIE not in sample.cookies
    assert sample.post('/v1/auth/sample', json={}).status_code == 403
    assert real.get('/v1/me').json()['id'] == user['id']
    newcomer, new_user = account('New LocalHands volunteer')
    assert newcomer.get('/v1/me').json()['id'] == new_user['id']


def test_hosted_demo_accepts_no_account_registration_or_sign_in(monkeypatch):
    monkeypatch.setattr(main, 'HACKATHON_DEMO', True)
    monkeypatch.setattr(main, 'HOSTED_SITE', True)
    visitor = TestClient(app)
    assert visitor.get('/v1/auth/config').json()['email_password'] is False
    credentials = {'email': 'demo-guest@example.com', 'name': 'New visitor', 'password': 'a-good-test-password'}
    assert visitor.post('/v1/auth/register', json=credentials).status_code == 403
    assert visitor.post('/v1/auth/login', json=credentials).status_code == 403
    assert visitor.get('/v1/me').status_code == 401


def test_quick_help_uses_open_public_fits_and_separate_donation_quantities():
    host, _ = account('Finder test host')
    volunteer, _ = account('Finder test volunteer')
    guest = TestClient(app)
    tag = uuid4().hex
    role = {**payload()['roles'][0], 'minutes': 15, 'participation_mode': 'remote'}
    def offer(label, *, volunteer_role=role, **changes):
        return create(host, title=f'{label} {tag}', roles=[volunteer_role], **changes)

    remote = offer('Short remote task', supplies=[])
    qualified = offer('Specialist remote task',
                      volunteer_role={**role, 'skills': ['Teaching']}, supplies=[])
    offer('Credentialed role', volunteer_role={**role, 'credential': 'Current certification'}, supplies=[])
    offer('Private role', visibility='private', supplies=[])
    start = datetime.now(timezone.utc) + timedelta(days=2)
    long_event = offer('Long fixed event', starts_at=start.isoformat(),
                       ends_at=(start + timedelta(hours=3)).isoformat())
    options = dict(quick=True, max_minutes=15, q=tag, contribution='remote')
    matches = guest.get('/v1/discover', params=options).json()
    assert [m['id'] for m in matches] == [remote['id']]
    assert matches[0]['quick_role_minutes'] == 15
    assert volunteer.post('/v1/profile', json={'skills': ['Teaching']}).is_success
    assert [m['id'] for m in volunteer.get('/v1/discover', params={**options, 'contribution': 'skills'}).json()] == [qualified['id']]
    donations = guest.get('/v1/discover', params={**options, 'contribution': 'goods'}).json()
    assert [m['id'] for m in donations] == [long_event['id']]
    assert donations[0]['quick_supply_id'] == 'plants'
    assert 'quick_role_minutes' not in donations[0]


def test_express_create_retry_reuses_one_private_draft():
    host, _ = account('Express test host')
    body = payload(visibility='private', request_key=uuid4().hex)
    created = host.post('/v1/community', json=body)
    assert created.is_success, created.text
    retried = host.post('/v1/community', json=body)
    assert retried.is_success and retried.json()['id'] == created.json()['id']
    assert 'creation_digest' not in retried.json()
    assert host.post('/v1/community', json={**body, 'visibility': 'public'}).status_code == 409
    assert TestClient(app).get(f"/v1/projects/{created.json()['id']}/community").status_code == 404
