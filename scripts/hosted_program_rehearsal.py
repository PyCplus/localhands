"""Milestone 1 reproducible two-session program rehearsal (local isolated or --base-url hosted target)."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
API_DIR = ROOT / 'services' / 'api'
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))


def run_rehearsal(base_url: str | None = None):
    if base_url:
        import httpx

        org = httpx.Client(base_url=base_url, timeout=20.0)
        vol = httpx.Client(base_url=base_url, timeout=20.0)
        vol2 = httpx.Client(base_url=base_url, timeout=20.0)
        sandbox = httpx.Client(base_url=base_url, timeout=20.0)
        cleanup = lambda: (org.close(), vol.close(), vol2.close(), sandbox.close())
        tmp = None
    else:
        for key in ('DATABASE_SCHEMA', 'AI_PLANNER_URL', 'AI_PLANNER_KEY', 'SUPABASE_URL', 'SUPABASE_PUBLISHABLE_KEY'):
            os.environ.pop(key, None)
        tmp = TemporaryDirectory(prefix='localhands-m1-rehearsal-')
        os.environ['AUTH_MODE'] = 'local'
        os.environ['LOCALHANDS_HACKATHON_DEMO'] = '1'
        os.environ['DATABASE_URL'] = 'sqlite:///' + str((Path(tmp.name) / 'm1.sqlite3')).replace('\\', '/')
        from fastapi.testclient import TestClient
        from app.db import engine
        from app.main import app, limits

        limits.clear()
        org = TestClient(app)
        vol = TestClient(app)
        vol2 = TestClient(app)
        sandbox = TestClient(app)
        def cleanup():
            for client in (org, vol, vol2, sandbox):
                client.close()
            engine.dispose()
            tmp.cleanup()

    try:
        health = org.get('/v1/health').json()
        assert health['status'] == 'ok', health

        def register(client, name, tag):
            email = f'{tag}-{uuid4().hex[:8]}@rehearsal.example'
            pw = 'LocalHands!2026Rehearsal'
            res = client.post('/v1/auth/register', json={
                'name': name, 'email': email, 'password': pw, 'confirmation_password': pw,
            })
            assert res.status_code == 200, res.text
            return res.json(), email, pw

        org_user, org_email, org_pw = register(org, 'Library Coordinator', 'org')
        vol1_user, vol1_email, vol1_pw = register(vol, 'Student Volunteer A', 'vol1')
        vol2_user, vol2_email, vol2_pw = register(vol2, 'Student Volunteer B', 'vol2')

        for c in (org, vol, vol2):
            prof = c.get('/v1/profile').json()
            prof.update(
                city='Claremont', region='California', country='United States',
                skills=['Logistics', 'Coordination'], matching_opt_in=True, matching_available=True,
                matching_capacity_minutes=480, onboarding_completed=True, onboarding_step=3,
            )
            assert c.post('/v1/profile', json=prof).status_code == 200

        start = datetime.now(timezone.utc) - timedelta(minutes=10)
        end = start + timedelta(hours=2)
        create = org.post('/v1/community', json={
            'title': 'Milestone 1 Library Shift Rehearsal',
            'goal': 'Reproduce a real two-user Saturday shift, seat release, replacement, and receipt verification.',
            'category': 'Education',
            'visibility': 'public',
            'starts_at': start.isoformat(),
            'ends_at': end.isoformat(),
            'timezone': 'America/Los_Angeles',
            'location': {'venue': 'Claremont Library Study Room', 'city': 'Claremont', 'region': 'California', 'country': 'United States'},
            'roles': [{
                'id': 'desk',
                'title': 'Library study desk helper',
                'description': 'Help check in neighborhood students.',
                'slots': 1,
                'minutes': 60,
                'skills': [],
                'commitment_type': 'one_off',
                'participation_mode': 'onsite',
                'transit_notes': 'Bus Route 12 stops across Harvard Ave',
                'venue_access': 'Step-free main entrance',
                'expense_policy': 'no_cost',
            }],
            'supplies': [],
        })
        assert create.status_code == 200, create.text
        pid = create.json()['id']

        def act(client, action, **data):
            rev = client.get(f'/v1/projects/{pid}/community').json()['revision']
            return client.post(f'/v1/projects/{pid}/community', json={'revision': rev, 'action': action, 'data': data})

        # 1. Fill and confirm vol1, then vol1 releases the final place cleanly
        assert act(vol, 'request_role', role_id='desk').status_code == 200
        s1 = org.get(f'/v1/projects/{pid}/community').json()['host']['role_signups'][-1]['id']
        assert act(org, 'confirm_role', signup_id=s1).status_code == 200
        assert act(vol, 'withdraw_role', signup_id=s1, reason='Class conflict').status_code == 200

        # 2. Replace with vol2
        assert act(vol2, 'request_role', role_id='desk').status_code == 200
        s2 = next(
            r['id'] for r in org.get(f'/v1/projects/{pid}/community').json()['host']['role_signups']
            if r['user_id'] == vol2_user['id'] and r['status'] == 'requested'
        )
        assert act(org, 'confirm_role', signup_id=s2).status_code == 200

        # 3. Verify service -> reload session -> retrieve receipt
        assert act(org, 'attendance', signup_id=s2, minutes=60).status_code == 200
        assert vol2.post('/v1/auth/logout', json={}).status_code == 200
        assert vol2.post('/v1/auth/login', json={'name': '', 'email': vol2_email, 'password': vol2_pw}).status_code == 200
        service = vol2.get('/v1/me/service').json()
        assert service['verified_minutes'] == 60
        receipt = next(r for r in service['records'] if r['project_id'] == pid)

        # 4. Concurrent final-seat competition via Arrival Station (strictly 1 reservation)
        shift2 = org.post('/v1/community', json={
            'title': 'Last Seat Concurrency Check',
            'goal': 'Confirm concurrent walk-in requests for the final place yield strictly one seat.',
            'category': 'Education',
            'visibility': 'public',
            'starts_at': start.isoformat(),
            'ends_at': end.isoformat(),
            'timezone': 'America/Los_Angeles',
            'location': {'venue': 'Claremont Library', 'city': 'Claremont', 'region': 'California', 'country': 'United States'},
            'roles': [{'id': 'door', 'title': 'Door greeter', 'description': 'Greet visitors.', 'slots': 1, 'minutes': 45, 'skills': []}],
            'supplies': [],
        })
        assert shift2.status_code == 200
        pid2 = shift2.json()['id']

        def walkin_call(label):
            return org.post(f'/v1/projects/{pid2}/arrival-station/walkin', json={
                'role_id': 'door', 'name': label, 'join_waitlist_if_full': False, 'request_key': str(uuid4()),
            })

        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(walkin_call, 'Walkin One')
            f2 = pool.submit(walkin_call, 'Walkin Two')
            codes = sorted([f1.result().status_code, f2.result().status_code])
        assert codes == [200, 409], f'Expected one 200 and one 409, got {codes}'

        # 5. Sandbox visitor stays isolated from real rehearsal projects
        if health.get('hackathon_demo'):
            assert sandbox.post('/v1/sandbox/start', json={'name': 'Isolation Check'}).status_code == 200
            sbx_discover = {p['title'] for p in sandbox.get('/v1/discover').json()}
            assert 'Milestone 1 Library Shift Rehearsal' not in sbx_discover
            assert sandbox.post('/v1/sandbox/exit', json={}).status_code == 200
            sandbox_isolated = True
        else:
            sandbox_isolated = 'not_enabled'

        return {
            'status': 'pass',
            'target': base_url or 'isolated_local_sqlite',
            'auth_mode': health.get('auth'),
            'storage': health.get('storage'),
            'email_delivery': health.get('email_delivery'),
            'checks': {
                'two_authenticated_sessions': True,
                'fill_release_last_place': True,
                'replacement_confirmed_and_verified': True,
                'session_reload_receipt_id': receipt['id'],
                'concurrent_final_seat_codes': codes,
                'sandbox_isolation': sandbox_isolated,
            },
        }
    finally:
        cleanup()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Run LocalHands Milestone 1 program rehearsal.')
    parser.add_argument('--base-url', default=None, help='Optional live HTTPS API/app URL to rehearse.')
    args = parser.parse_args()
    report = run_rehearsal(args.base_url)
    print(json.dumps(report, indent=2))
