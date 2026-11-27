# LocalHands M4–M8 Permission, State-Transition & Graphics Architecture

Prepared November 19, 2026 alongside implementing Milestones M4–M8 and the full website graphics overhaul. Every persistence extension uses existing SQLAlchemy tables (`projects`, `community_priorities`, `priority_support`, `poll_ideas`, `poll_answers`, `contributions`, `inbox_messages`, `social_notices`, `resource_organizations`, `resource_publications`) and revisioned `Project.state` JSON documents so the 29 ORM tables remain 100% parity-aligned with `infra/supabase/migrations/*.sql`.

---

## 1. M4 — Community Ideas Become Accountable Outcomes

- **Similar-idea discovery (`GET /v1/ideas/similar`)**: Computes normalized token similarity inside the exact `area_key` (`city|region|country`) before creating a new `PollIdea`. Never merges or alters existing `PollIdea` titles silently; residents pick an existing idea explicitly or submit their own wording.
- **Anti-inflation & geographic provenance**: `GET /v1/ideas` and `GET /v1/ideas/similar` report `distinct_participants` via `COUNT(DISTINCT poll_answers.user_id)` alongside `scope`. Repeating similar submissions or changing ballot rank never inflates distinct resident counts.
- **Follow-only updates (`POST /v1/priorities/{priority_id}/support`)**: Residents may enable `notify: true` with `kinds: []` without offering time, supplies, or organizing. `supporters` counts active support offers (`bool(kinds)`); `followers` counts update subscribers (`bool(notify)`).
- **6-stage Accountable Progress Trail (`PriorityDetail.trail`)**: Computes strictly public aggregates across linked `public_opportunity` campaigns:
  1. `idea` (originating `PollIdea` distinct resident count & scope, or completed public source request),
  2. `organizer_response` (public campaign title, organizer name, timestamp; private venues/instructions omitted),
  3. `planned_action` (open/closed/reopened counts, role places, requested supply units),
  4. `verified_activity` (canonical `Contribution` aggregates: verified volunteer minutes, supply points, attendance count, distinct contributors — excluding 0-minute/0-point organizer outcome markers),
  5. `host_outcome` (explicitly labeled host-reported narrative `priority.outcome` and public `outcome_reviews` state/needs-review flag, separated visually and structurally from canonical ledger credits),
  6. `unresolved_needs` (open role places, unreceived supply units, reopened/partial state).
- **No credit for promises/suggestions**: Submitting ideas, ranking ballots, following priorities, or sending pledges awards zero points, minutes, or badges.

---

## 2. M5 — Pilot Readiness Kit & Consented In-App Feedback

- **Offline readiness templates (`docs/pilot-kit/`)**: Plain-language organizer checklist, volunteer/organizer consent & dispute explainer, and internal pilot report template requiring separate permission before naming or quoting participants.
- **Consented feedback (`GET/POST /v1/projects/{pid}/pilot-feedback`)**:
  - Stored under `Project.state['pilot_feedback']` without modifying `Project.revision` or granting credits.
  - Restricted to organizer and `confirmed`/`attended` participants (`403` for non-participants, `404` for outsiders on private projects).
  - Requires `consent_to_share_with_organizer: true` (`422` otherwise). Organizer `GET` returns anonymized aggregate metrics (`response_count`, `avg_clarity_rating`, `avg_admin_minutes`, stripped `friction_points` and `suggestions`) with respondent IDs and names omitted. Participants can revise only their own submission.

---

## 3. M6 — Partner-to-Partner Campaign Coordination

- **Separation from single-org links**: Preserves `preparation.py`'s existing same-owner/same-organization constraints untouched.
- **Reciprocal consent (`GET/POST /v1/projects/{pid}/partners`)**:
  - Only an organizer of a currently verified `ResourceOrganization` (`verified_at` set) can `invite` a verified partner organization's public campaign/mission (up to 6 active/pending links per campaign).
  - Starts in `status='invited'` and delivers an in-app `InboxMessage` to the partner host. Only the partner project's owner can `accept` or `decline` (`403` for host self-accept or unrelated third party).
- **Deterministic lock ordering & cycle prevention**:
  - Multi-project mutations (`invite`, `accept`, `decline`, `revoke`) acquire row-level locks on all referenced `Project` rows in strictly ascending lexicographic `project.id` order (`UPDATE projects SET revision = revision WHERE id = :pid`) to prevent cross-organization deadlocks.
  - BFS reachability over `invited` + `active` outbound partner links rejects direct or transitive cycles (`409 Conflict`).
- **Minimum shared projection**:
  - `partner_evidence()` exposes strictly `{link_id, partner_org_name, partner_project_id, partner_title, agreed_scope, agreed_quantity, status, blocks_kits, verified_count, needed_count, available, stale, revoked, confirmed_at, reference_hash}` — omitting volunteer names, credentials, private submissions, work notes, and internal messages. Unpublished, stale, or abandoned partners are redacted from public viewers (`status` flag + redacted title).
- **Revocation & single-counting**:
  - Either partner host may `revoke` with a reason (5–300 chars). Revocation preserves immutable audit history (`status='revoked'`, reason, timestamp) and leaves all volunteer signups, pledges, receipts, and verified contributions intact on both campaigns while blocking `blocks_kits` kit reservation/verification.
  - `mission_control.py` and `outcomes.py` track `partner_dependencies` and `partner_verified_references` (`reference_hash` in snapshots) strictly separate from local `verified_minutes` and `received_units` so no contribution is double-counted.

---

## 4. M7 — Repeatable Shifts & Fair Waitlist Offers

- **Bounded recurrence (`POST /v1/series`, `GET /v1/series/{series_id}`, `POST /v1/series/{series_id}/edit`)**:
  - Creates 2–12 explicit `Project` occurrences (`weekly` or `biweekly`) using `zoneinfo.ZoneInfo(tz)` wall-clock arithmetic so recurring start/end local wall times remain stable across DST transitions while storing true UTC timestamps.
  - `edit` supports `scope='single'` or `scope='future_uncommitted'` (updates only future occurrences lacking `confirmed`/`attended` signups or active pledges, returning `updated_ids` and `skipped_committed_ids` without silently altering existing commitments).
- **Opt-in FIFO waitlist (`GET/POST /v1/projects/{pid}/waitlist`)**:
  - Documented rule: FIFO among opted-in volunteers matching current role skills and free of schedule overlaps (`contexts(db, ...)`), excluding prior declines/withdrawals.
  - Expiring offer reserves 1 seat (`active_waitlist_holds` checked in `community.py` `role_counts`, `confirm_role`, and `accept_role_invite` so concurrent responses cannot oversubscribe `slots`), sends an in-app `InboxMessage`, and requires recipient-only `accept_offer` (rechecking skills/overlap/capacity under lock). Expiry (`sweep`) or `decline_offer` advances cleanly to the next eligible volunteer.
  - **Fair non-competing handoff**: If a cancellation triggers an active `Shift Rescue` incident (`shift_rescue.py`) or targets a `credential` / `'First aid'` role requiring manual qualification review, waitlist auto-promotion yields cleanly and records explicit handoff state (`shift_rescue_active` / `manual_credential_review`). Completed occurrences retain independent `Contribution` ledgers, and `event_reminders.py` uses unique `project_id` per occurrence for reminder deduplication.

---

## 5. M8 & Complete Website Graphics Overhaul

- **Shared React Native UI (`apps/client/src/Workspace.tsx`) + Desktop Shell (`apps/desktop/`)**: `Workspace.tsx` implements real mobile views sharing `api.ts` + `community-api.ts` with runtime `setApiBase()`. `apps/desktop/src-tauri/` provides a clean Tauri 2 configuration loading `../../client/dist` (`web.output: "single"`). Built installers remain explicitly gated on native Rust/Cargo, Android SDK/EAS, and macOS/Xcode availability (`docs/m8-platform-audit.md`).
- **Graphics redesign**: Original vector identity (`public/localhands.svg`, `BrandMark.web.tsx`), six bespoke category artworks (`CategoryArt.web.tsx`), redrawn `NeighborhoodIllustration.web.tsx` and `CoordinationArt.web.tsx`, mathematically symmetric 10-badge set (`Badges.web.tsx`) with unclipped `viewBox="0 0 96 96"`, crisp `CommunityPoints.web.tsx` coin, unique `useId()` SVG `<defs>` across all components (`Planner.web.tsx` arrows), and dedicated Dark-theme palette rules in `theme.css`.
