import uuid

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from test_api import account
from app.db import AuthIdentity, SessionLocal, User
from app.main import app, limits

PASSWORD = 'first-good-password'
RESET_PASSWORD = 'another-good-password'
CONFIRM = 'test-confirmation-token'
RECOVERY = 'test-recovery-token'


@pytest.fixture
def provider(monkeypatch):
    subject = str(uuid.uuid4())
    email = subject + '@test.example'
    calls = []
    state = {'confirmed': False, 'recovered': False, 'email': email, 'password': PASSWORD, 'auto_confirm': False}
    monkeypatch.setenv('AUTH_MODE', 'supabase')
    monkeypatch.setenv('SUPABASE_URL', 'https://relaygraph-test.supabase.co')
    monkeypatch.setenv('SUPABASE_PUBLISHABLE_KEY', 'sb_publishable_test')
    limits.clear()

    def fake(method, url, *, json, headers, timeout):
        assert headers['apikey'] == 'sb_publishable_test'
        assert timeout <= 10
        prefix = 'https://relaygraph-test.supabase.co/auth/v1'
        assert url.startswith(prefix)
        path = url.removeprefix(prefix)
        calls.append(path)
        user = {'id': subject, 'email': state['email'], 'user_metadata': {'display_name': 'Test Neighbor'}}
        if state['confirmed']:
            user['email_confirmed_at'] = '2026-11-05T00:00:00Z'
        session = {'user': user, 'access_token': 'provider-access-token', 'refresh_token': 'provider-refresh-token'}
        if path == '/signup':
            assert method == 'POST' and json['email'] == state['email'] and json['data']['display_name'] == 'Test Neighbor'
            return httpx.Response(200, json=session if state['auto_confirm'] else user)
        if path == '/token?grant_type=password':
            assert method == 'POST'
            if json['password'] != state['password']:
                return httpx.Response(400, json={'error_code': 'invalid_credentials'})
            if not state['confirmed']:
                return httpx.Response(400, json={'error_code': 'email_not_confirmed'})
            return httpx.Response(200, json=session)
        if path == '/verify':
            assert method == 'POST'
            if json == {'token_hash': CONFIRM, 'type': 'email'} and not state['confirmed']:
                state['confirmed'] = True
                user['email_confirmed_at'] = '2026-11-05T00:00:00Z'
                return httpx.Response(200, json=session)
            if json == {'token_hash': RECOVERY, 'type': 'recovery'} and state['confirmed'] and not state['recovered']:
                state['recovered'] = True
                return httpx.Response(200, json=session)
            return httpx.Response(403, json={'error_code': 'otp_expired'})
        if path == '/user':
            assert method == 'PUT' and headers['Authorization'] == 'Bearer provider-access-token'
            state['password'] = json['password']
            return httpx.Response(200, json=user)
        if path in {'/resend', '/recover'}:
            assert method == 'POST' and json.get('email')
            assert (json.get('type') == 'signup') == (path == '/resend')
            return httpx.Response(200, json={}) if json['email'] == state['email'] else httpx.Response(400, json={'error_code': 'user_not_found'})
        raise AssertionError(path)

    monkeypatch.setattr('app.managed_auth.httpx.request', fake)
    return state, calls


def test_confirmation_creates_profile_only_after_verification_and_preserves_identity(provider):
    state, _ = provider
    client = TestClient(app)
    email = state['email']
    credentials = {'name': 'Test Neighbor', 'email': email, 'password': PASSWORD}
    assert client.get('/v1/auth/config').json()['email_confirmation']
    response = client.post('/v1/auth/register', json=credentials)
    assert response.json() == {'status': 'confirmation_required', 'email': email}
    assert 'set-cookie' not in response.headers
    assert client.post('/v1/auth/login', json=credentials).status_code == 403
    with SessionLocal() as db:
        assert db.scalar(select(User).where(User.email == email)) is None
    response = client.post('/v1/auth/confirm', json={'token_hash': CONFIRM})
    assert response.status_code == 200
    assert 'provider-' not in response.text + response.headers['set-cookie']
    user_id = response.json()['id']
    profile = client.get('/v1/profile').json()
    profile.update(skills=['Gardening'], onboarding_completed=True)
    assert client.post('/v1/profile', json=profile).status_code == 200
    assert client.post('/v1/auth/confirm', json={'token_hash': CONFIRM}).status_code == 400
    assert client.post('/v1/auth/logout').status_code == 200
    assert client.post('/v1/auth/login', json=credentials).json()['id'] == user_id
    assert client.get('/v1/profile').json()['skills'] == ['Gardening']


def test_password_recovery_changes_password_and_revokes_other_sessions(provider):
    state, calls = provider
    state['confirmed'] = True
    client, other = TestClient(app), TestClient(app)
    credentials = {'email': state['email'], 'password': PASSWORD}
    assert client.post('/v1/auth/login', json=credentials).status_code == 200
    assert other.post('/v1/auth/login', json=credentials).status_code == 200
    for action in ('recover', 'resend'):
        replies = [client.post(f'/v1/auth/{action}', json={'email': e}) for e in (state['email'], 'unknown@test.example')]
        assert all(r.status_code == 200 and r.json() == {'ok': True} for r in replies)
    payload = {'token_hash': RECOVERY, 'password': RESET_PASSWORD, 'confirmation_password': RESET_PASSWORD}
    assert client.post('/v1/auth/reset', json={**payload, 'confirmation_password': PASSWORD}).status_code == 422
    assert '/verify' not in calls
    assert client.post('/v1/auth/reset', json=payload).json() == {'ok': True}
    assert client.get('/v1/me').status_code == other.get('/v1/me').status_code == 401
    assert client.post('/v1/auth/reset', json=payload).status_code == 400
    assert client.post('/v1/auth/login', json=credentials).status_code == 401
    assert client.post('/v1/auth/login', json={**credentials, 'password': RESET_PASSWORD}).status_code == 200


def test_managed_auth_never_claims_local_account_by_email(provider, monkeypatch):
    state, _ = provider
    monkeypatch.setenv('AUTH_MODE', 'local')
    local, user = account('Existing organizer')
    monkeypatch.setenv('AUTH_MODE', 'supabase')
    state.update(email=user['email'], confirmed=True)
    assert local.get('/v1/me').status_code == 401
    login = local.post('/v1/auth/login', json={'email': user['email'], 'password': PASSWORD})
    assert login.status_code == 409 and 'set-cookie' not in login.headers
    with SessionLocal() as db:
        assert db.scalar(select(AuthIdentity).where(AuthIdentity.user_id == user['id'])) is None


def test_provider_misconfiguration_and_auth_validation_do_not_create_sessions(provider, monkeypatch):
    state, calls = provider
    state['auto_confirm'] = True
    client = TestClient(app)
    body = {'email': state['email'], 'password': PASSWORD, 'name': 'Test Neighbor'}
    response = client.post('/v1/auth/register', json=body)
    assert response.status_code == 503 and 'set-cookie' not in response.headers
    response = client.post('/v1/auth/reset', json={'token_hash': 'private!', 'password': 'secret', 'confirmation_password': 'secret'})
    assert response.status_code == 422 and 'private!' not in response.text and 'secret' not in response.text
    monkeypatch.setenv('SUPABASE_PUBLISHABLE_KEY', 'sb_secret_never-use-this')
    assert client.post('/v1/auth/login', json=body).status_code == 503
    assert calls == ['/signup']


def test_sample_session_does_not_call_provider_or_create_real_project(provider):
    _, calls = provider
    client = TestClient(app)
    assert client.post('/v1/auth/sample', json={}).status_code == 200
    assert client.get('/v1/me').json()['email'].endswith('@example.invalid')
    project = {'title': 'Sample garden', 'goal': 'Practice coordinating a community garden with volunteers.'}
    assert client.post('/v1/projects', json=project).status_code == 403
    assert client.post('/v1/projects', json={**project, 'demo': True}).status_code == 200
    assert calls == []
