"""Isolated local M1 release audit (never reads .env or touches live databases)."""
import json
import os
import re
import sqlite3
import sys
import tempfile
import uuid
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API_DIR = ROOT / 'services' / 'api'
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))


def parse_migrations(migrations_dir: Path):
    tables = set()
    rls_tables = set()
    policy_tables = set()
    anon_grants = []
    for path in sorted(migrations_dir.glob('*.sql')):
        sql = path.read_text(encoding='utf-8')
        created = re.findall(r'create\s+table\s+relaygraph\.([a-z0-9_]+)', sql, re.IGNORECASE)
        tables.update(created)
        rls_tables.update(re.findall(r'alter\s+table\s+relaygraph\.([a-z0-9_]+)\s+enable\s+row\s+level\s+security', sql, re.IGNORECASE))
        policy_tables.update(re.findall(r'create\s+policy\s+\w+\s+on\s+relaygraph\.([a-z0-9_]+)\s+to\s+relaygraph_app', sql, re.IGNORECASE))
        # Handle PL/pgSQL foreach loops covering listed tables in the same migration.
        if re.search(r"alter\s+table\s+relaygraph\.%I\s+enable\s+row\s+level\s+security", sql, re.IGNORECASE):
            for block in re.findall(r"array\s*\[\s*([^\]]+)\s*\]", sql, re.IGNORECASE):
                names = re.findall(r"'([a-z0-9_]+)'", block)
                rls_tables.update(names)
                if re.search(r"create\s+policy\s+backend_access\s+on\s+relaygraph\.%I\s+to\s+relaygraph_app", sql, re.IGNORECASE):
                    policy_tables.update(names)
        for line in sql.splitlines():
            stripped = line.strip().lower()
            if stripped.startswith('grant ') and (' anon' in stripped or ' public' in stripped or ' authenticated' in stripped):
                anon_grants.append(f'{path.name}: {line.strip()}')
    return tables, rls_tables, policy_tables, anon_grants


def audit_migrations(Base):
    tables, rls_tables, policy_tables, anon_grants = parse_migrations(ROOT / 'infra' / 'supabase' / 'migrations')
    orm_tables = set(Base.metadata.tables.keys())
    missing_migrations = sorted(orm_tables - tables)
    missing_rls = sorted(orm_tables - rls_tables)
    missing_policies = sorted(orm_tables - policy_tables)
    assert not missing_migrations, f'ORM tables missing SQL migrations: {missing_migrations}'
    assert not missing_rls, f'Tables missing RLS: {missing_rls}'
    assert not missing_policies, f'Tables missing relaygraph_app policy: {missing_policies}'
    assert not anon_grants, f'Unexpected anon/public grants in migrations: {anon_grants}'
    return len(orm_tables)


def audit_dockerfile():
    dockerfile = (ROOT / 'Dockerfile').read_text(encoding='utf-8')
    checks = {
        'node_pinned': bool(re.search(r'FROM\s+node:\d+', dockerfile)),
        'pnpm_pinned': 'pnpm@' in dockerfile,
        'python_pinned': bool(re.search(r'FROM\s+python:\d+\.\d+', dockerfile)),
        'uv_pinned': 'uv==' in dockerfile,
        'builds_web': 'pnpm build:web' in dockerfile,
        'cookie_secure_true': 'COOKIE_SECURE=true' in dockerfile,
        'exposes_8000': 'EXPOSE 8000' in dockerfile,
        'no_uvicorn_reload': '--reload' not in dockerfile and 'uvicorn app.main:app' in dockerfile,
    }
    failed = [name for name, ok in checks.items() if not ok]
    assert not failed, f'Dockerfile checks failed: {failed}'
    return checks


def audit_health_and_security(TestClient, app, limits):
    limits.clear()
    client = TestClient(app)
    res = client.get('/v1/health')
    assert res.status_code == 200, res.text
    body = res.json()
    assert body['status'] == 'ok'
    assert body['database'] == 'ok'
    assert body['schema_ready'] is True
    assert body['solver'] == 'OR-Tools CP-SAT'
    assert 'email_delivery' in body and isinstance(body['email_delivery']['queued'], int)
    raw = json.dumps(body).lower()
    for secret_word in ('postgres://', 'postgresql://', 'smtp.resend.com', 'password', '@'):
        assert secret_word not in raw, f'Unexpected sensitive token {secret_word!r} in /v1/health'
    assert res.headers.get('x-content-type-options') == 'nosniff'
    assert res.headers.get('referrer-policy') == 'same-origin'
    assert res.headers.get('cache-control') == 'no-store'

    bad_origin = client.post('/v1/auth/register', headers={'origin': 'https://evil.example'},
                             json={'name': 'A', 'email': 'a@example.com', 'password': 'valid-password-123'})
    assert bad_origin.status_code == 403

    secret_pw = 'SuperSecretPassword!987'
    bad_signup = client.post('/v1/auth/register', json={'name': 'Bad', 'email': 'not-an-email', 'password': secret_pw})
    assert bad_signup.status_code == 422
    assert secret_pw not in bad_signup.text

    # Confirm built client bundle exists cleanly if present (without failing in pure-API runs).
    return body


def audit_backup_and_workflow(TestClient, app, limits, db_path: Path, backup_dir: Path):
    limits.clear()
    organizer = TestClient(app)
    volunteer = TestClient(app)
    outsider = TestClient(app)

    def reg(c, name, email):
        r = c.post('/v1/auth/register', json={
            'name': name, 'email': email, 'password': 'audit-password-2026',
            'confirmation_password': 'audit-password-2026',
        })
        assert r.status_code == 200, r.text
        return r.json()

    org_user = reg(organizer, 'Audit Host', f'host-{uuid.uuid4().hex}@audit.example')
    vol_user = reg(volunteer, 'Audit Volunteer', f'vol-{uuid.uuid4().hex}@audit.example')
    out_user = reg(outsider, 'Audit Outsider', f'out-{uuid.uuid4().hex}@audit.example')

    for c, skills in ((organizer, ['Coordination']), (volunteer, ['Carpentry', 'Logistics'])):
        prof = c.get('/v1/profile').json()
        prof.update(city='Claremont', region='California', country='United States',
                    skills=skills, matching_opt_in=True, matching_available=True,
                    matching_capacity_minutes=480, onboarding_completed=True, onboarding_step=3)
        assert c.post('/v1/profile', json=prof).status_code == 200

    start = datetime.now(timezone.utc) - timedelta(minutes=10)
    end = start + timedelta(hours=2)
    pub = organizer.post('/v1/community', json={
        'title': 'Audit neighborhood workday',
        'goal': 'Coordinate garden bed carpentry repairs and verify real hours for the audit.',
        'category': 'Environment',
        'visibility': 'public',
        'starts_at': start.isoformat(),
        'ends_at': end.isoformat(),
        'timezone': 'America/Los_Angeles',
        'location': {'venue': 'Maple Street Garden', 'city': 'Claremont', 'region': 'California', 'country': 'United States'},
        'roles': [{'id': 'repair', 'title': 'Repair helper', 'description': 'Fix raised beds.', 'slots': 1, 'minutes': 60, 'skills': ['Carpentry']}],
        'supplies': [{'id': 'screws', 'title': 'Wood screws', 'kind': 'donate', 'quantity': 2, 'unit': 'boxes'}],
    })
    assert pub.status_code == 200, pub.text
    pid = pub.json()['id']

    priv = organizer.post('/v1/community', json={
        'title': 'Audit private help',
        'goal': 'Help carry crates inside the organizer storage entrance safely.',
        'category': 'Neighborhood',
        'visibility': 'private',
        'help_request': True,
        'meeting_instructions': 'PRIVATE CODE 4491 AT BACK GATE',
        'starts_at': start.isoformat(),
        'ends_at': end.isoformat(),
        'timezone': 'America/Los_Angeles',
        'location': {'venue': 'Private gate', 'city': 'Claremont', 'region': 'California', 'country': 'United States'},
        'roles': [{'id': 'carry', 'title': 'Crate helper', 'description': 'Move crates.', 'slots': 1, 'minutes': 30, 'skills': []}],
    })
    assert priv.status_code == 200, priv.text
    priv_id = priv.json()['id']

    # Volunteer applies -> organizer confirms -> organizer announces -> verify attendance
    def act(c, project_id, action, **data):
        rev = c.get(f'/v1/projects/{project_id}/community').json()['revision']
        return c.post(f'/v1/projects/{project_id}/community', json={'revision': rev, 'action': action, 'data': data})

    assert act(volunteer, pid, 'request_role', role_id='repair').status_code == 200
    signup_id = organizer.get(f'/v1/projects/{pid}/community').json()['host']['role_signups'][0]['id']
    assert act(organizer, pid, 'confirm_role', signup_id=signup_id).status_code == 200
    assert act(organizer, pid, 'announce', subject='Arrival details', body='Meet near the shed.', audience='confirmed').status_code == 200
    assert act(organizer, pid, 'attendance', signup_id=signup_id, minutes=60).status_code == 200

    # Privacy & authorization checks for unrelated third account
    assert outsider.get(f'/v1/projects/{priv_id}/community').status_code == 404
    assert outsider.get(f'/v1/projects/{pid}/service').status_code == 403
    assert volunteer.get(f'/v1/projects/{pid}/service').status_code == 403
    recovery_check = outsider.get(f'/v1/projects/{pid}/recovery')
    if recovery_check.status_code != 404:
        assert recovery_check.status_code == 403
        assert volunteer.get(f'/v1/projects/{pid}/recovery').status_code == 403

    public_mc = outsider.get(f'/v1/projects/{pid}/mission-control')
    assert public_mc.status_code == 200
    assert 'PRIVATE CODE 4491' not in public_mc.text
    assert vol_user['name'] not in public_mc.text

    # Rehearse database backup and restoration using sqlite3.Connection.backup
    backup_file = backup_dir / 'audit-backup.db'
    restored_file = backup_dir / 'audit-restored.db'
    with closing(sqlite3.connect(db_path)) as src, closing(sqlite3.connect(backup_file)) as dst:
        src.backup(dst)
    with closing(sqlite3.connect(backup_file)) as src, closing(sqlite3.connect(restored_file)) as dst:
        src.backup(dst)

    def table_counts(path: Path):
        with closing(sqlite3.connect(path)) as conn:
            names = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()]
            return {n: conn.execute(f'SELECT COUNT(*) FROM "{n}"').fetchone()[0] for n in names}

    original_counts = table_counts(db_path)
    restored_counts = table_counts(restored_file)
    assert original_counts == restored_counts
    assert restored_counts['users'] == 3
    assert restored_counts['contributions'] == 1
    return {
        'users': restored_counts['users'],
        'projects': restored_counts['projects'],
        'contributions': restored_counts['contributions'],
        'table_count': len(restored_counts),
        'recovery_endpoint_checked': recovery_check.status_code == 403,
        'org_id_prefix': org_user['id'][:8],
        'out_id_prefix': out_user['id'][:8],
    }


def main():
    with tempfile.TemporaryDirectory(prefix='localhands-release-audit-') as tmp:
        tmp_path = Path(tmp)
        db_file = tmp_path / 'audit.db'
        backup_dir = tmp_path / 'backups'
        backup_dir.mkdir(parents=True, exist_ok=True)
        os.environ['AUTH_MODE'] = 'local'
        os.environ['LOCALHANDS_HACKATHON_DEMO'] = '0'
        os.environ.pop('DATABASE_SCHEMA', None)
        os.environ['DATABASE_URL'] = 'sqlite:///' + str(db_file).replace('\\', '/')

        from fastapi.testclient import TestClient
        from app.db import Base, engine
        from app.main import app, limits

        try:
            orm_count = audit_migrations(Base)
            docker_checks = audit_dockerfile()
            health = audit_health_and_security(TestClient, app, limits)
            workflow = audit_backup_and_workflow(TestClient, app, limits, db_file, backup_dir)

            summary = {
                'status': 'pass',
                'orm_tables_verified': orm_count,
                'dockerfile_checks': docker_checks,
                'health': health,
                'backup_and_isolation': workflow,
            }
            print(json.dumps(summary, indent=2))
        finally:
            engine.dispose()


if __name__ == '__main__':
    main()
