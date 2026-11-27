# LocalHands M1 Release Audit & Operational Readiness Record

Recorded November 19, 2026 against local isolated verification runs. Never claim hosted deployment, live PostgreSQL concurrency, or external partner pilots from local audit runs alone.

## 1. Safe Operational Health Signal (`GET /v1/health`)

`services/api/app/main.py` exposes an unauthenticated read-only readiness endpoint (`Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin`) that preserves core metadata and adds safe operational signals:

- **Database probe**: executes `SELECT 1` via SQLAlchemy (`database: "ok"` on `200`, or HTTP `503` with `status: "degraded"` and `database: "error"` on `SQLAlchemyError`).
- **Schema & capability flags**: `schema_ready`, `resource_map_ready`, `skill_evidence_ready`, `cookie_secure` (`COOKIE_SECURE=true` in production), `planner_configured`, `solver` (`"OR-Tools CP-SAT"`), `auth`, `storage`, and `hackathon_demo`.
- **Aggregate email delivery status**: `email_delivery` reports `{configured, mode, queue_status, queued, due, failed}` computed solely from aggregate integer counts on `notification_emails`.
- **Strict secret redaction**: `/v1/health` never emits DSNs, hostnames, passwords, SMTP credentials/usernames, exception stack traces, user IDs, or recipient email addresses. Verified by `services/api/tests/test_release_health.py`.

## 2. Local Release Audit (`pnpm release:audit`)

`scripts/release_audit.py` runs inside an isolated temporary SQLite directory (never reading `.env` or mutating live data) and asserts:

| Check | Outcome | Verified details |
| --- | --- | --- |
| ORM <-> Supabase SQL parity & RLS | Pass | 29 ORM tables matched across `infra/supabase/migrations/*.sql`; all 29 tables enable RLS with `relaygraph_app` policies; zero unexpected `anon` / `public` / `authenticated` grants. |
| Production container config (`Dockerfile`) | Pass | `node_pinned`, `pnpm_pinned`, `python_pinned`, `uv_pinned`, `builds_web`, `cookie_secure_true`, `exposes_8000`, `no_uvicorn_reload` all `true`. |
| Security & `/v1/health` redaction | Pass | `200` on `/v1/health`, `schema_ready: true`, zero credential/email tokens leaked, `nosniff` + `same-origin` + `no-store` headers present, `403` on untrusted `Origin`, password redacted from `422` validation output. |
| Multi-account workflow & privacy | Pass | Three isolated accounts (organizer, volunteer, outsider) execute role signup, host confirmation, targeted announcement, and hour verification (`contributions: 1`); outsider gets `404` on private listing and `403` on `/service` and `/recovery`; public `/mission-control` redacts private codes and volunteer names. |
| SQLite backup & restore parity | Pass | `sqlite3.Connection.backup()` backup -> restore matches table counts identically across all 29 tables (`users: 3`, `projects: 2`, `contributions: 1`). |

## 3. Pending Hosted Rollout & Pilot Gates

These items remain external deployment gates and are intentionally listed as **unverified**:

1. **Hosted PostgreSQL migration & multi-worker concurrency**: running `infra/supabase/migrations/*.sql` against the live hosted PostgreSQL target and re-verifying concurrent claim/invite/pledge revision conflicts across multiple API workers.
2. **Public HTTPS deployment & TLS**: deploying the container image (e.g. Koyeb), configuring custom domain TLS with `COOKIE_SECURE=true`, and checking `GET /v1/health` over HTTPS.
3. **Live transactional email delivery**: configuring verified Resend/SMTP credentials, verifying inbox delivery, and confirming `email_delivery.configured: true` without stalled queue backlog.
4. **External partner organization pilot**: rehearsing real organizer and volunteer onboarding, review approvals, and recovery workflows with a live community partner.
