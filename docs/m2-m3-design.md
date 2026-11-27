# M1 Health Audit, M2 Campaign Experience, and M3 Explainable Recovery — Permission & State-Transition Design

Prepared November 19, 2026 before implementing the M1 local audit/health additions, M2 campaign experience, and M3 explainable recovery view. These additions reuse the existing canonical database tables and optimistic versioned `Project.state` JSON document without adding new tables or schema migrations.

## 1. M1 — Safe Operational Health Signal & Local Release Audit

### Health endpoint (`GET /v1/health`)
- **Public read-only operational signal**: preserves existing fields (`status`, `product`, `planner_configured`, `solver`, `auth`, `storage`, `hackathon_demo`) and adds:
  - `database`: `'ok'` after `SELECT 1`, or `'error'` (`503` HTTP status, `status: 'degraded'`) on `SQLAlchemyError`.
  - `schema_ready`, `resource_map_ready`, `skill_evidence_ready`: boolean flags computed from `resource_map_available(db)` and `skill_evidence_available(db)`.
  - `cookie_secure`: boolean reflecting `COOKIE_SECURE == 'true'`.
  - `email_delivery`: `{configured, mode ('smtp' | 'in_app_only'), queue_status ('disabled' | 'ok' | 'backlog' | 'attention' | 'unavailable'), queued, due, failed}` where counts come strictly from aggregate integer counts on `notification_emails`.
- **Strict omission boundary**: `/v1/health` must never emit connection URLs, hostnames, credentials, SMTP usernames/hosts, exception messages, recipient email addresses, or user/project IDs.

### Local release audit (`scripts/release_audit.py`)
- Uses an isolated temporary SQLite database (never reading or writing `.env` or live database records).
- Verifies ORM ↔ SQL migration parity (`Base.metadata.tables` vs `infra/supabase/migrations/*.sql`) and RLS + `relaygraph_app` policies, production `Dockerfile` defaults, security/CORS/no-store headers, database backup/restore via `sqlite3.Connection.backup()`, and two-account + third-account authorization/privacy boundaries.
- Hosted rollout (Koyeb deploy, custom domain HTTPS, live hosted PostgreSQL concurrency check, live SMTP verification against deployed URL) remains an explicit separate release gate recorded in `docs/release-audit.md`.

---

## 2. M2 — One Clear Campaign Experience (`campaign_guide.py`)

### Read-only projection (`brief`, `viewer_status`, `ways_to_help`, `availability_conflicts`)
Attached directly to `GET /v1/projects/{pid}/mission-control` while keeping all existing `mission-control` fields unchanged. Calling `mission-control` never mutates `Project`, `Membership`, `RoleInvitation`, or `UserProfile`.

### Location & privacy contract
- `brief.location_policy` exposes only one of three public modes (`remote`, `public_venue`, `approximate_area`) and a human-readable `privacy_note`.
- Private `meeting_instructions` (from quick-help/member views) and private `pickup_site` strings (from delivery trips) are **strictly omitted** from `brief` and `ways_to_help`.
- `brief.organization` exposes only `{name, kind, verified}` from `resource_organizations` when `resource_map_available(db)` is true.

### Readiness & Ways You Can Help rules
- `brief.readiness_summary` separates four canonical states: `verified_count` (`complete`), `accepted_count` (`covered`), `missing_count` (`blocked`), and `total_count`, plus `primary_blocker` (prioritizing `preparation` with `blocks_kits=True`, then preparation, roles, kits, goods, equipment, transport, tasks).
- **Closed or ended efforts**: when `is_closed(state)` or `opportunity_ended(state, instant)` is true, `ways_to_help` returns `[]` with `ways_to_help_note` explaining the effort is closed to new applications and offers.
- **No implied calendar feasibility or automatic commitment**:
  - LocalHands checks only recorded LocalHands commitments (`contexts(db, [user_id])`) for schedule overlaps. Any overlapping open role moves into `availability_conflicts` and is excluded from `ways_to_help`.
  - When a signed-in user's `matching_available` is `False`, `matching_capacity_minutes < role.minutes`, profile locality is missing, the event has a fixed `starts_at..ends_at` window, or a role has a `credential`, the suggestion includes an explicit `availability_prompt` asking the volunteer to check/confirm before applying.
  - Signed-out visitors receive public suggestions tagged `eligibility: 'sign_in_required'` with an explicit prompt to sign in and confirm skills/time; `viewer_status` is `None`.
  - Kit `contribution_plan` suggestions explicitly link to `tab: 'mission'`, `target: 'lh-contribution-plan'` and state conditional shared-pool impact and receipt requirements.

---

## 3. M3 — Explainable Recovery Rehearsal (`recovery_view.py`)

### Endpoint & authorization (`GET /v1/projects/{pid}/recovery`)
- Requires authenticated user (`current(request, db)` → `401` if signed out).
- Project must exist, must not be an `equipment_asset`, and must be viewable (`public_opportunity(db, project)` or `Membership` → otherwise `404`).
- Must satisfy `organizer(project, user)` (`403` for non-organizer members, including event coordinators/helpers and volunteers).
- Strictly read-only: never modifies `Project.revision`, `role_signups`, `RoleInvitation`, or `state`.

### Separated disruption buckets (never interchangeable solver variables)
1. `missing_volunteers`: non-delivery roles with open vacancies or withdrawal/decline history (solved via OR-Tools CP-SAT role recruitment or Shift Rescue).
2. `missing_stock`: goods/equipment with `received < quantity`, custody exceptions, or disputed equipment loans (resolved only via supply offers and host receipts).
3. `blocked_preparation`: incomplete linked Skill Missions from `source_evidence` (resolved only via each source mission's review workflow).
4. `missing_transport`: non-terminal `delivery_jobs` (resolved via recipient approval, driver invitation consent, and verified pickup/drop-off handoffs).

### Before / After, Constraints, Exclusions & Privacy
- `before_after` separates `preserved_commitments` (`confirmed` / `attended` signups — never modified by recovery), `disrupted_places` (withdrawn signups + declined `RoleInvitation` rows), `pending_invitations`, and conditional `if_proposals_accepted_count` (explicitly noting zero automatic commitments).
- `recruitment_engine.fit` attaches `constraints_checked` strings per candidate. `recruitment.build_recruitment` attaches `pool_diagnostics` containing **aggregate integers only** (`opted_in_checked`, `filtered_already_committed`, `filtered_declined_or_withdrawn`, `filtered_schedule_conflict`, `filtered_unavailable_or_capacity`, `filtered_skill_or_area`, `filtered_contact_or_quiet_limit`). Non-members filtered out by schedule conflict or opt-out/capacity **never** have their names, IDs, addresses, emails, or coordinates exposed.
- `excluded_for_role` names **only** people already recorded in this project's own withdrawn `role_signups` or declined `recruitment_exclusions` whose `role_signature` matches the current role.

### Stale proposal detection & `409 Conflict` enforcement
- Non-unpublish project mutations in `community_action` retain `state['recruitment']` with its original `revision` (clearing it only on `unpublish`, `accept_role_invite`, or recomputing on cancellation/decline/cancel-invite).
- `recovery_view` checks both revision mismatch (`run['revision'] != project.revision`) and live candidate drift (read-only opt-in/eligibility check on proposed `user_id`s). If either changed, `solver_analysis.is_stale = True` with an explicit `stale_reason`, the UI disables invitation dispatch and prompts safe recalculation (`find_volunteers`), and `POST /v1/projects/{pid}/community` (`invite_volunteer`) enforces `409 Conflict` if `run['revision'] != p.revision` or `verify_candidate` fails.

### No-feasible-replacement handling
- When CP-SAT proves `OPTIMAL` with 0 proposals for an unfilled role (or after exclusions), `unfilled` surfaces role-specific `honest_next_steps` (manual credential review, splitting/broadening skills, shorter shifts, adjusting conflicting time windows, enabling Shift Rescue, or sharing a private join code) without fabricating candidates.
