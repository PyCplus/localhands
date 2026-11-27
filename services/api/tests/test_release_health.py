import re
from pathlib import Path
import time

from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from test_api import account
import app.main as main_module
from app.db import Base, NotificationEmail, SessionLocal


def test_health_reports_database_schema_and_safe_email_counts(monkeypatch):
    client = TestClient(main_module.app)
    res = client.get('/v1/health')
    assert res.status_code == 200, res.text
    body = res.json()
    assert body['status'] == 'ok'
    assert body['product'] == 'LocalHands'
    assert body['solver'] == 'OR-Tools CP-SAT'
    assert body['database'] == 'ok'
    assert body['schema_ready'] is True
    assert body['resource_map_ready'] is True
    assert body['skill_evidence_ready'] is True
    assert body['email_delivery']['mode'] == 'in_app_only'
    assert body['email_delivery']['queue_status'] == 'disabled'

    _, user = account('Health queue user')
    now_ts = int(time.time())
    with SessionLocal() as db:
        db.add(NotificationEmail(
            id='health-queued-' + user['id'][:8],
            recipient_id=user['id'],
            kind='event-reminder',
            source_id='proj-1',
            state='queued',
            attempts=0,
            next_attempt_at=now_ts - 5,
            expires_at=now_ts + 3600,
        ))
        db.add(NotificationEmail(
            id='health-failed-' + user['id'][:8],
            recipient_id=user['id'],
            kind='direct-message',
            source_id='msg-1',
            state='failed',
            attempts=2,
            next_attempt_at=now_ts + 60,
            expires_at=now_ts + 3600,
        ))
        db.commit()

    monkeypatch.setattr(main_module, 'configured_transport', lambda: object())
    res2 = client.get('/v1/health')
    assert res2.status_code == 200
    delivery = res2.json()['email_delivery']
    assert delivery['configured'] is True
    assert delivery['mode'] == 'smtp'
    assert delivery['queue_status'] == 'attention'
    assert delivery['queued'] >= 1
    assert delivery['due'] >= 1
    assert delivery['failed'] >= 1
    text = res2.text
    assert user['email'] not in text
    assert user['id'] not in text


def test_health_returns_503_on_database_error_without_leaking_details(monkeypatch):
    class BrokenSession:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def execute(self, *args, **kwargs):
            raise SQLAlchemyError('postgresql://secret:pw@db.internal:5432/prod')

    monkeypatch.setattr(main_module, 'SessionLocal', lambda: BrokenSession())
    res = TestClient(main_module.app).get('/v1/health')
    assert res.status_code == 503
    body = res.json()
    assert body['status'] == 'degraded'
    assert body['database'] == 'error'
    assert body['schema_ready'] is False
    assert body['email_delivery']['queue_status'] == 'unavailable'
    assert 'secret' not in res.text and 'db.internal' not in res.text


def test_orm_tables_match_supabase_migrations():
    migrations_dir = Path(__file__).resolve().parents[3] / 'infra' / 'supabase' / 'migrations'
    migrated = set()
    for path in migrations_dir.glob('*.sql'):
        sql = path.read_text(encoding='utf-8')
        migrated.update(re.findall(r'create\s+table\s+relaygraph\.([a-z0-9_]+)', sql, re.IGNORECASE))
    assert set(Base.metadata.tables.keys()) <= migrated
