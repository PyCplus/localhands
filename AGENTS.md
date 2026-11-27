# LocalHands — Product contract and implementation guide

This file is the authoritative guide for humans and coding agents working anywhere in this workspace. Follow the user's latest instructions when they change this plan. Record substantial architecture changes here so subsequent work stays consistent.

## 1. What we are building

**Name:** LocalHands  
**Tagline:** Turn community goals into coordinated action.

LocalHands is a standalone, cross-platform community coordination application. An organizer describes a goal; AI proposes a structured task dependency graph; people review it; volunteers opt in with skills and capacity; a mathematical solver proposes assignments; organizers approve invitations; volunteers accept or decline. When circumstances change, the system proposes repairs while protecting existing commitments.

The core technical contributions are:

1. Validated AI-assisted decomposition of community goals into editable directed acyclic task graphs.
2. Constraint-based task assignment and recovery with verifiable feasibility, understandable explanations, and human consent.

The product must support real accounts, shared persisted projects, and interactions between different people. A dashboard filled with seeded data, a chatbot, a local-storage demo, or a hosted landing page alone does not meet the objective.

The intended distribution is web, iOS, Android, and Windows. Build a maintainable shared application rather than four unrelated implementations. Native mobile builds and a Windows installer are explicit deliverables on the roadmap. App Store and Google Play publication are separate release steps and must never be claimed before actually completed.

## 2. Initial planning state and implementation status

Implementation has now been authorized, web first. Consult `docs/implementation-status.md` for the actual delivered state, verification, and remaining gaps. The list below records the initial state before implementation, not the current inventory. The prototype has been preserved in `experiments/static-prototype/`.

The signup audit is documented in `docs/account-workflow.md`. Preserve atomic local user/profile/session creation, normalized email validation, resumable optional onboarding, explicit privacy choices, and the distinction between named normal accounts and private sample sandboxes. Hosted email confirmation/recovery remains pending Supabase/SMTP configuration; never imply it already sends email. Keep internal user ownership stable during managed-identity migration and do not silently link accounts by unverified email alone.

The app defaults to real local accounts with opaque server-side cookie sessions and SQLAlchemy persistence (SQLite by default, configurable PostgreSQL). An optional Supabase Auth adapter uses server-to-server email/password and email-link operations, maps verified provider subjects to stable internal IDs, and retains the same cookie boundary for the web app. Do not link local accounts solely by email. Keep hosted app tables in a private PostgreSQL schema. See `docs/account-workflow.md` for deployment and live verification. The web UI is an Expo `.web.tsx` adapter; native views and Windows packaging remain deferred. Project plans and matching state use versioned JSON documents with optimistic transactional revision checks. Preserve the service/domain boundaries when replacing adapters.

As of this guide's creation:

- The workspace contains an unfinished exploratory static prototype in `relaygraph/`.
- Existing files include `dist/index.html`, `dist/styles.css`, `dist/engine.js`, `server.mjs`, and `package.json`. The HTML references an application script that has not been implemented. The declared test command also has no tests yet. Do not describe this prototype as a working application.
- `dist/engine.js` contains a small JavaScript branch-and-bound assignment experiment and template-based task planning. Templates are not live AI generation.
- A private Sites project was registered during exploration. Its local identity is in `relaygraph/.openai/hosting.json`; no completed application has been published in this session.
- This guide supersedes the earlier static-site direction. Do not continue the Sites publishing workflow by default. Hosting is infrastructure, not the product architecture. Use the standalone build below.
- The present user request is to create this guide first. Do not interpret this file as a request to start implementing all phases immediately.

When implementation is requested, first inspect the actual files, report what exists, and begin Phase 0. Preserve useful exploratory code for reference; move it to `experiments/static-prototype/` during migration before creating new export output in `dist/`. Do not lose the hosting identity accidentally or copy prototype identity into unrelated applications.

## 3. Hackathon requirements and project fit

The supplied CSC Winter Sparkathon rules are the source for this section. The user supplied a local attachment titled “About the challenge…” on November 1, 2026. Copy its contents into `docs/hackathon-rules.md` during project setup; do not make future contributors depend on a machine-specific attachment path.

### Required submission material

- Project name.
- Short description of the community problem.
- Explanation of what the project does.
- Demo link, screenshots, video, or other working evidence.
- Tools, technologies, APIs, datasets, hardware, and AI tools used.
- AI-use disclosure explaining how the team used AI.
- Team member names.
- Source code, build files, or design files if available.

Teams may have up to four members. A 1–2 minute demo video is optional and encouraged. Social-media and Discord participation are optional. Prize eligibility requires opting in and accepting eligibility terms referenced in the resources; those terms were not included in the supplied text. Check those resources before claiming eligibility. No submission deadline or build-window restrictions were supplied; verify them rather than inventing dates or assumptions about permitted prior work.

### Translate judging into evidence

| Criterion | Evidence LocalHands should show |
| --- | --- |
| Learning | Explain the graph validator, assignment variables, constraints, consent transitions, recovery, and one engineering tradeoff. |
| Design | An organizer and a volunteer can each finish their essential workflow without coaching. |
| Creativity | Demonstrate preserving commitments while repairing a plan after a decline or withdrawal. |
| Functionality | Two separate authenticated sessions interact with the same saved project; invalid operations are rejected. |
| Impact | Show how a real club, school, library, or neighborhood group could coordinate an actual activity. |

AI assistance is allowed. Disclose it candidly. Distinguish AI used to build the software from AI features running inside the product. Do not imply student-authored work where an assistant generated it, fabricate users or testimonials, or hide a fixture behind an “AI generated” label.

## 4. Scope and release priorities

### Community Resource Map expansion

Follow [the expansion proposal](docs/COMMUNITY_RESOURCE_MAP_EXPANSION.md) and [the implementation mapping](docs/resource-map-implementation.md). Keep projects and their contribution records canonical. A map publication adds verified organization provenance, freshness and public location only. Giving uses triangles, volunteer roles use circles, and color encodes server-calculated need. Protect residential locations and credential evidence, preserve human consent, and exercise live transitions with clearly labeled isolated demo data.

### Neighborhood connections and recognition

Follow `docs/LOCALHANDS_PRODUCT_ROADMAP.md` and the rehearsal in `docs/demo-script.md`. Small help requests reuse the existing role and contribution flows. Keep precise meeting instructions out of project and discovery summaries. Community priorities link expressions of interest to planned work and organizer-reported outcomes. Public profiles require opt-in, shared-event context stays between confirmed participants, and accepted friendships gate message sending. Badge awards follow verified contributions and retain their acknowledgment state across devices. Demo actions stay isolated from real accounts, rankings, and inboxes.

### LocalHands matching expansion (authorized November 8, 2026)

The product name is now LocalHands. Follow `docs/localhands-matching.md` for opted-in local volunteer retrieval, skill requirements, bounded CP-SAT role allocation, human-approved invitations, and automatic recovery after cancellations. Existing database/schema/cookie identifiers are compatibility details. Preserve them during the rename. A recommendation never creates a commitment. Hosted runtime database login and email delivery must be verified before claiming the app is connected end to end.

The local API is now configured to use the private Supabase PostgreSQL schema through a restricted runtime login with TLS verification. Its SQLite source was backed up and existing records were verified after copying. Password authentication remains in FastAPI while Supabase email delivery is pending. Track authoritative applied SQL files in `infra/supabase/migrations/`. Keep `.env`, CLI `.temp/` files, and runtime credentials private. The app and Supabase project's displayed names are LocalHands.

### Community platform expansion (authorized November 1, 2026)

The user's new requirements supersede the original deferral of discovery, gamification, and announcements. Follow `docs/community-platform-plan.md`, written before this expansion. The main experience now includes dated **community events**, undated **community goals**, volunteer roles with optional skill requirements, borrowing/donation supply requests, host-confirmed attendance/hours/supply points, badge progress, local/global opt-in rankings, optional private address/location preferences, radius discovery, and role/person-targeted in-app announcements. Preserve the task graph and consent-based optimizer as a dedicated coordination workspace. Existing data must remain intact. Never publish sample opportunities as real, award points for promises or samples, expose a home address, or imply email delivery from an inbox message.

Development uses `pnpm setup:app` and `pnpm start`; the launcher builds changed client source and reuses an existing LocalHands listener rather than starting a second process on port 8000. API development reloads backend changes. See the status document for actual verification and remaining integration limits.

### Hackathon vertical slice — must work

1. Organizer signs in and creates a project from a natural-language goal.
2. Backend calls a real planning provider and validates its structured response.
3. Organizer edits tasks, skills, effort, and dependencies and approves a versioned plan.
4. A second user joins through a project code or link and explicitly opts in.
5. Volunteer sets project-specific skills, effort capacity, and availability.
6. Backend runs a real constraint solver and saves a proposal with coverage and explanations.
7. Organizer approves selected invitations; volunteers see and accept or decline their own invitations.
8. A decline or withdrawal creates a recovery need. A new proposal preserves unaffected accepted assignments.
9. Task progress respects dependencies. All meaningful state survives reloads and is visible in both sessions.
10. Demonstrate the same core workflow in the web app and at least one installable native mobile development/preview build.

If provider credentials are unavailable, manual plan creation must still work. A visibly labeled fixture can support demonstrations and tests, but live AI planning remains incomplete until verified with the provider.

### Platform release targets

| Target | Deliverable | Evidence required |
| --- | --- | --- |
| Web | Independently deployed responsive client and reachable API | Two-user workflow on the deployed environment. |
| Android | Installable development/preview build; later Play production bundle | Installation and essential workflow on a device or emulator. |
| iOS | Development/TestFlight build; later App Store submission | Device or simulator evidence and recorded build environment. |
| Windows | Tauri application with bundled client and installer | Install, launch, sign in, and interact with shared project state. |

Complete the vertical slice before expanding platform polish. Prove the Windows packaging route early with a tiny compatibility spike. If time is short, honestly report untested platforms as pending; do not substitute “works in a browser on Windows” for an installer or “Expo Go opens” for a store build.

### Defer until the core works

Public discovery feeds, chat, social follows, recommendation feeds, gamification, donations, payments, background location, full offline synchronization, recurring schedules, cross-project global capacity scheduling, external calendar sync, multi-person task crews, and generalized workforce scheduling.

Initial tasks have one responsible volunteer. Split a task into explicit subtasks when several people must contribute. Capacity is scoped to one project planning window, not an unimplemented universal calendar.

## 5. Architecture decision

Use a modular monorepo with a universal client and a separate API. These are planned choices, not claims that scaffolding already exists.

| Area | Default choice | Purpose |
| --- | --- | --- |
| Shared client | TypeScript, React Native, Expo, Expo Router, React Native Web | Native iOS/Android screens and the web client from shared features. |
| Windows shell | Tauri 2 containing the exported web client | Installable desktop window with a narrowly scoped native bridge. |
| API | Python, FastAPI, Pydantic | Authenticated domain operations, graph validation, planning, optimization. |
| Solver | Google OR-Tools CP-SAT | Integer constraint optimization with explicit solve status. |
| Persistence | PostgreSQL, initially Supabase-hosted | Transactional shared state and managed authentication. |
| Authentication | Supabase Auth | Real identities and verified bearer tokens across clients. |
| Backend database layer | SQLAlchemy and Alembic | Explicit transactions, migrations, and repeatable database setup. |
| Client data access | Typed API client and TanStack Query | Fetching, mutation state, cache invalidation, reconnect handling. |
| Client schemas | Zod, generated API types where practical | Form validation and contract checking. |
| Graph rendering | Shared graph layout and React Native SVG; platform adapters if needed | Interactive, readable dependencies without coupling the domain to a browser library. |
| Verification | Pytest, React Native Testing Library, Playwright; native smoke tests | Solver, API, permissions, user flow, and platform behavior. |

Why this structure: the hard work lives in independently testable backend services and shared client features. Mobile uses React Native views. Windows uses an embedded web renderer with packaged local assets; it is not a separately implemented native Windows UI. All clients use the same HTTPS API and database.

Expo and Tauri compatibility is an integration to prove, not a promised turnkey template. Use Expo web single-page export for authenticated dynamic routes. Explicitly select `web.output: "single"` for the desktop-compatible client, keep API routes in FastAPI, and test exported routing inside Tauri. Do not accidentally depend on an Expo server-rendering default or a development server in a packaged installer. A web-specific graph component must have a usable mobile counterpart.

Do not put the Python solver inside mobile bundles. Do not require the desktop installer to start a local Python server. Avoid introducing a second backend framework, message broker, Kubernetes, or a separate AI-agent orchestration layer for the initial build.

### Intended repository layout

```text
AGENTS.md
README.md
package.json                      # pinned package manager, workspace commands
pnpm-workspace.yaml
pnpm-lock.yaml
.env.example                      # placeholders only
.github/workflows/ci.yml
apps/
  client/
    app/                          # Expo Router routes only
    src/
      features/                   # auth, projects, planning, graph, team, matching
      components/
      platform/                   # session storage, links, desktop adapters
      theme/
    app.config.ts
    eas.json
    package.json
  desktop/
    src-tauri/
    package.json                  # shell build copies/bundles Expo web output
services/
  api/
    app/
      api/                        # routes, auth, request schemas
      domain/                     # graph rules and assignment transitions
      services/                   # planner, matching, recovery
      db/                         # models and transactions
      main.py
    migrations/
    tests/
    pyproject.toml
    uv.lock
    Dockerfile
packages/
  contracts/                      # API types, skill identifiers, client schemas
  api-client/
  graph-layout/                   # pure layout data, not UI widgets
infra/
  compose.yaml                    # local Postgres/API as needed
  supabase/                       # auth/local configuration if used
scripts/
docs/
  architecture.md
  development.md
  solver.md
  demo-script.md
  ai-disclosure.md
  hackathon-rules.md
  release-checklist.md
experiments/static-prototype/
```

Use pnpm for the TypeScript workspace and uv for Python. Pin supported versions after checking current official compatibility; commit both lockfiles. Do not install arbitrary “latest” versions throughout the repository or maintain several competing lockfiles.

## 6. Domain model and persistence

Use UUID primary keys, UTC timestamps, foreign keys, explicit enums/check constraints, and migrations. Store user-facing project dates with an IANA timezone when needed. Effort is integer minutes; display friendly hours in the client. Reject negative, nonfinite, or out-of-range numeric values.

| Entity | Essential fields and rules |
| --- | --- |
| Profile | Auth user ID, display name; no public email listing. |
| Project | Owner, title, goal, timezone, planning window, lifecycle, current approved plan ID, revision. |
| Membership | Project, user, role (`organizer` or `volunteer`), opted-in flag; unique project/user pair. Owner has organizer membership. |
| VolunteerAvailability | Membership, minute capacity for this project's window, available flag, version. |
| Skill / MemberSkill | Controlled skill IDs; optional declared proficiency later. Free-text labels cannot silently become trusted skill IDs. |
| PlanVersion | Project, version number, state (`draft`, `approved`, `superseded`), source (`ai`, `manual`, `fixture`), model metadata if AI, creator. |
| Task | Plan version, stable logical task ID, title, description, effort minutes, priority, progress state. |
| TaskSkill | Task and required skill ID. Initial policy requires all listed skills. |
| TaskDependency | Task and predecessor in the same plan; unique pair; no self-edge. |
| MatchRun | Input revision/hash, plan ID, solver configuration, status, objective values/bounds, wall time, created by, superseded flag. |
| MatchProposal | Run, task, proposed volunteer or unmatched reason; no invitation or commitment implied. |
| Assignment | Stable task, volunteer membership, originating proposal, state, invitation time, response time, optional expiry. |
| Decline | Task, volunteer, reason optional, constraint-context/version; controls exclusion from automatic reinvites. |
| ActivityEvent | Project, actor, entity, event type, safe structured metadata, timestamp; append-only. |
| JoinCode | Project, hashed random code/token, expiry, revocation; membership creation requires explicit opt-in. |

Enforce at most one active invitation/accepted assignment per task using a database constraint where possible. Track completed assignments separately from proposals. Store exact match input snapshots or immutable references sufficient to reproduce decisions without logging secrets.

Project revision increments on changes that affect matching: plan approval, membership opt-in, skills, capacity, availability, assignment responses, cancellations, and completion. Check revision and active state within transactions, not only in the client.

Plan approval is versioned. Editing a draft is safe; modifying an approved plan creates a new draft. Do not mutate accepted task effort, requirements, identity, or dependencies silently. Require explicit release/reconfirmation for materially changed committed work. Preserve historical plans and audit events.

## 7. Permission and consent contract

- Organizers manage project goals, plans, membership links, and invitation approvals.
- Volunteers manage only their own skills, capacity, opt-in, invitation responses, and withdrawal.
- Members can read the project information needed to coordinate; outsiders cannot enumerate project rosters or private plans.
- A match proposal is never a commitment. Organizer approval creates an invitation. Only that invited user can accept it.
- Initial implementation uses in-app invitations. Do not claim email, push, or SMS delivery without an actual delivery integration.
- Role checks happen in the API for every protected operation. Verify token signature, issuer, audience, and expiry using the selected authentication provider's supported verification method.
- PostgreSQL connections through a privileged backend role can bypass Supabase row-level security. Never assume RLS protects a privileged FastAPI connection: perform explicit project/user authorization before each query/mutation. Also enable and test appropriate RLS on tables exposed through Supabase's client-facing data API, or remove such exposure.
- Never place database passwords, service-role credentials, AI-provider keys, signing keys, or admin tokens in any client bundle. Public client configuration is public, regardless of `.env` filename.
- Limit join attempts and expensive planning/solver requests. Use request IDs, safe logs, bounded input sizes, and per-user/project throttles.
- Include a simple profile/data deletion flow before a public release. Minimize personal data, especially given the school/community use case.

### Assignment state machine

```text
proposal --organizer approval--> invited --volunteer acceptance--> accepted
                                      \--volunteer decline----> declined
                                      \--organizer cancel-----> canceled
                                      \--expiry, if enabled---> expired
accepted --volunteer withdrawal--> withdrawn
accepted --organizer release----> released
accepted --task completion------> completed
```

Proposals live in match-run records, not as active assignments. Terminal assignment records remain history. Any organizer release is explicit and visible to the affected person. Capacity reductions that conflict with existing reservations return a conflict and the affected tasks; guide the volunteer through explicit withdrawal/release rather than silently dropping commitments.

Use server idempotency keys for invitation approval and other retry-prone writes. In a transaction, recheck authorization, revision, invitation state, eligibility, and capacity. A second response or stale proposal returns a clear `409 Conflict`, not a duplicate assignment.

## 8. Planning and graph validation

Create a `PlanningProvider` interface so provider-specific SDK code stays outside the domain layer. Select one live provider at implementation time, document model/configuration, and keep credentials on the backend. Use structured output constrained to the request schema when supported.

Input: goal, audience, target date or project window, approximate participant count, constraints, allowed skill taxonomy, and maximum task count. Initial limit: 20 tasks and 20 volunteers per optimization request; adjust only after measuring. Describe limits honestly in the UI.

Output: project summary and an array of tasks with temporary IDs, title, description, integer effort minutes, priority, required skill IDs, predecessor IDs, and assumptions. No volunteers are assigned by the planner.

Validate before persisting a reviewable draft:

1. Response parses and matches schema, length limits, numeric bounds, and known skill IDs.
2. IDs are unique; dependencies reference existing tasks in the same plan.
3. No self-dependencies, duplicate edges, or cycles. Use topological sort or DFS with a visiting set.
4. Effort is positive and plausible; no empty titles or missing essential task fields.
5. Graph exposes roots, downstream tasks, and warnings for isolated tasks or questionable estimates.
6. Provider text is untrusted content. It must not execute code, change roles, send invitations, or override system rules.

Allow one bounded corrective provider retry for malformed output; otherwise return an actionable validation error and preserve manual editing. Handle timeout, unavailable service, and rate limits. Never substitute a template while displaying “AI generated.” Show assumptions and estimates for organizer review. Only explicit approval activates a plan.

The graph represents prerequisites, not a computed calendar. Show which tasks are ready and which are blocked. A task can start only when all predecessors are complete. Use topological layers for layout. Effort estimates do not prove a deadline is achievable; do not label an effort-based critical path as an actual schedule.

## 9. Mathematical assignment model

Implement the authoritative solver in `services/api/app/services/matching/`. Keep input/output objects independent from HTTP and database frameworks. The existing JavaScript experiment is only a reference or small-instance test oracle.

### MVP assumptions

- One volunteer owns each assignable task.
- Every required skill must be present; missing skills are hard exclusions.
- Only opted-in, currently available project members are eligible.
- Capacity is total effort remaining within this project's planning window. Completed effort counts against that window's contributed budget; do not free it accidentally and overbook the volunteer.
- Pending invitations reserve effort until declined, canceled, or expired; accepted work is fixed.
- Dependencies constrain task execution, not the ability to invite someone to a future blocked task.
- The MVP does not solve calendar overlap, room availability, shifts, or global capacity across projects. Fixed-time events need an explicit availability/acknowledgment check before invitations; do not promise calendar feasibility.

### Variables and hard constraints

For task `t` and eligible volunteer `v`, define binary `x[t,v]`. Let `u[t]` be 1 when a task is uncovered. Let `e[t]` be integer effort minutes and `c[v]` be remaining capacity after completed effort.

```text
sum_v x[t,v] + u[t] = 1                 for every unfinished task
sum_t e[t] * x[t,v] <= c[v]             for every volunteer
x[t,v] = 0                             for ineligible or declined task/person pairs
x[t,v] = 1                             for valid accepted assignments and pending invitations
```

Fixed reservations appear in the same capacity equation exactly once. Do not subtract their effort from `c[v]` and also include them in the sum. Completed tasks leave the unfinished task set, while their effort is deducted from the original window budget. Detect contradictory locked inputs before solving and return a conflict with details; never relax accepted work behind the user's back.

### Objective and honest solver status

Use sequential lexicographic stages rather than unexplained giant weights:

1. Maximize priority-weighted coverage; default equal task priorities until the UI supports explicit organizer priorities.
2. At that coverage, minimize changes to still-valid previously proposed assignments. Accepted assignments and pending invitations remain hard constraints regardless.
3. At the earlier proven objective values, minimize maximum utilization, then a deterministic tie-break if time remains.

Represent utilization with bounded scaled integers, handling zero-capacity volunteers by excluding them from positive-effort assignments. Document scale and rounding. Set a total solve budget, initially 5 seconds across stages, and limit worker concurrency.

Freeze an objective value as optimal only after that stage returns `OPTIMAL`. If time expires with `FEASIBLE`, keep the feasible incumbent and report that optimality is unproven; do not claim a true lexicographic optimum. Handle `UNKNOWN`, `INFEASIBLE`, and `MODEL_INVALID` separately. A partial feasible plan is allowed because `u[t]` explicitly represents gaps. Inconsistent fixed commitments can still make the model infeasible.

Record input hash, revisions, seed, workers, solve duration, statuses, objective values, and available bounds. Tests can use a deterministic configuration; production should promise validity, not identical tie choices on every platform/version.

### Explanations

Derive explanations from actual constraints and selected results:

- “Maya has Programming and Teaching; this adds 180 minutes, leaving 120 minutes of project capacity.”
- “Leo's accepted assignment was preserved.”
- “No opted-in available member has all the required skills.”
- “Qualified members exist, but their remaining capacity is insufficient.”
- “This person previously declined this task and is excluded from automatic reinvitation.”
- “Coverage and competing tasks prevented this assignment in the current solution; optimality is unproven.”

Do not call all unmatched tasks mathematically impossible. Simple diagnostics can identify missing eligibility or individual capacity; otherwise explain competition and solver limits. Recommendations such as splitting effort or recruiting a skill are suggestions that require human review. AI-generated prose must never override computed feasibility.

## 10. Recovery and concurrency

On decline, withdrawal, unavailability, or an approved plan change:

1. Commit the user's explicit action and an audit event atomically.
2. Increment project revision and mark incompatible proposals stale.
3. Record the affected task/person exclusion when appropriate.
4. Show “Plan needs attention” and the resulting capacity or coverage gap.
5. Run recovery on a fresh immutable input snapshot, fixing unaffected accepted work and pending invitations.
6. Save the repair proposal with before/after differences and solver status.
7. Organizer reviews changes and approves new invitations; proposed substitutes are not auto-committed.

Make a volunteer unavailable only with an explicit explanation of which invitations/work will be canceled or withdrawn and explicit confirmation of their intended withdrawal. Keep historical assignments visible. Decline exclusions persist until that volunteer explicitly changes willingness or the task changes materially; organizers cannot silently clear them to reinvite repeatedly.

Solver work must run outside a long database lock. Read a revisioned snapshot, solve, then verify the revision again when saving and when approving invitations. Mark stale results unusable. Concurrent organizers must not double-book a task or exceed capacity. Use project-level transactional locking or equivalent serializable domain writes with conflict handling, plus database uniqueness constraints.

For the initial bounded model, execute the solver in a bounded worker thread/process rather than blocking the async API event loop. If durations grow beyond the request timeout, add persisted jobs and polling as a measured next step; do not fake background work with an untracked process.

## 11. API contract

Prefix routes with `/v1`. Publish FastAPI's OpenAPI schema and generate/check TypeScript types from it. Requests include bearer identity; state-changing requests include an expected revision where needed. UUIDs in URLs are not authorization.

| Operation | Intended route |
| --- | --- |
| Current profile | `GET /v1/me`, `PATCH /v1/me` |
| Create/list projects | `POST /v1/projects`, `GET /v1/projects` |
| Read/update project | `GET /v1/projects/{id}`, `PATCH /v1/projects/{id}` |
| Create/revoke joining link | `POST /v1/projects/{id}/join-codes`, `DELETE /v1/projects/{id}/join-codes/{codeId}` |
| Join explicitly | `POST /v1/join` |
| Read members | `GET /v1/projects/{id}/members` |
| Update own participation | `PATCH /v1/projects/{id}/members/me` |
| Generate/manual-create draft | `POST /v1/projects/{id}/plans` with explicit source |
| Read/edit draft | `GET /v1/projects/{id}/plans/{planId}`, `PATCH /v1/projects/{id}/plans/{planId}` |
| Approve draft | `POST /v1/projects/{id}/plans/{planId}/approve` |
| Optimize/recover | `POST /v1/projects/{id}/match-runs` |
| Read proposal | `GET /v1/projects/{id}/match-runs/{runId}` |
| Approve selected invitations | `POST /v1/projects/{id}/match-runs/{runId}/invitations` |
| Read assignments | `GET /v1/projects/{id}/assignments` |
| Respond/withdraw/cancel | `POST /v1/projects/{id}/assignments/{assignmentId}/actions` |
| Change task progress | `POST /v1/projects/{id}/tasks/{taskId}/progress` |
| Read activity | `GET /v1/projects/{id}/activity?cursor=...` |

Use consistent errors with `code`, readable `message`, `field_errors` when applicable, and `request_id`. Distinguish unauthenticated (`401`), forbidden (`403` or non-enumerating `404`), invalid (`422`), stale/conflicting (`409`), throttled (`429`), and provider/service failures. Paginate lists and bound payloads. Do not return internal tracebacks or private model prompts to ordinary clients.

## 12. Product experience and visual direction

Build a focused collaboration tool with its own identity. The organizer's first meaningful action is creating a community goal; the volunteer's is deciding how to help. A conversational assistant can be added later, but the main workflow is structured and direct.

Primary screens:

1. Sign in and lightweight onboarding.
2. My projects, with create and join actions and meaningful empty state.
3. Goal setup: what, who benefits, approximate size, window, constraints.
4. Plan review: editable task list alongside a dependency graph on wide screens.
5. Team: opt-in status, skills, capacity, invite/join management.
6. Match review: coverage, per-person load, explanations, unfilled tasks, approval controls.
7. My invitations and commitments: accept, decline, withdraw, complete.
8. Project progress and activity: ready work, blocked work, changes needing attention.

Use restrained colors, clear type, intentional spacing, and a small accessible design system. A forest/neutral palette is a starting direction, not a requirement to preserve unfinished prototype styling. Avoid stock marketing sections, generic AI sparkle decoration, fabricated metrics, and dashboards whose controls do nothing. Use real state to decide what to show. Explain “Why this match?” near the assignment.

Mobile uses touch-friendly lists and task details as its primary graph alternative. Do not shrink a desktop graph until labels become unreadable. Graphs should support selection, zoom/pan where implemented, dependency direction, and an equivalent accessible list. Never rely on color alone for state.

Include keyboard operation, focus management, screen-reader labels, sufficient contrast, scalable text, and loading/error/empty/retry states. Keep code/API terminology out of ordinary product flows. Display proposal versus invitation versus commitment clearly. On reconnect, refetch authoritative state before consequential actions; initial offline behavior is read-only cached viewing with a visible stale indicator.

## 13. Step-by-step implementation sequence

Each phase has a tangible exit condition. Finish a usable vertical slice before broadening the scope. Update `docs/implementation-status.md` with completed work, verification evidence, and remaining gaps. Do not declare success from file creation alone.

### Phase 0 — Preserve, decide, and prove platform foundations

1. Inventory the workspace and preserve the static experiment under `experiments/` without deleting useful work.
2. Copy supplied hackathon rules into the repository. Record deadline, team, available devices, credentials, and actual event eligibility terms when known.
3. Create the monorepo layout, root scripts, ignore rules, environment examples, and architecture notes. Initialize source control if still absent; do not commit secrets or generated build output.
4. Scaffold an Expo TypeScript client with supported dependency versions and a tiny FastAPI health endpoint.
5. Render one shared screen on web and Android/iOS development tooling.
6. Export the client in SPA mode and load bundled assets inside a minimal Tauri Windows shell. Test a nested route and API connectivity after a packaged launch.
7. Verify an accessible graph-rendering approach on web and native with three nodes and two dependencies.

**Exit:** documented platform/toolchain proof, or clearly recorded blockers and a justified adapter adjustment. No full feature work depends on an untested Windows integration assumption.

### Phase 1 — Database, identity, and real shared projects

1. Define migrations for profiles, projects, memberships, skills, participation, join codes, and activity.
2. Configure authentication redirects and session adapters for web, native mobile, and desktop.
3. Implement JWT verification and reusable project-role checks in FastAPI.
4. Add project creation, membership listing, explicit code-based joining, and own-profile/capacity editing.
5. Connect client forms and queries to the real API. Use seed data only through a separate demo command/environment.
6. Test with organizer and volunteer accounts in separate sessions, including outsider denial.

**Exit:** two users see the same durable project, and unauthorized membership/role operations fail server-side.

### Phase 2 — Manual plans, immutable versions, and graph behavior

1. Add plan, task, task-skill, and dependency migrations.
2. Implement pure graph validation and tests for missing references, self-edges, cycles, duplicates, and invalid effort.
3. Implement draft creation/editing and approval with revision checks.
4. Build task editor, graph/list views, dependency controls, and readiness calculation.
5. Preserve existing approved versions and reject silent edits to committed tasks.

**Exit:** a user can manually create, validate, review, approve, reload, and view a real dependency plan on web and mobile.

### Phase 3 — Live AI-assisted planning

1. Define provider-neutral planning request/response schemas and bounded inputs.
2. Integrate one provider through server-only configuration; use its current official SDK documentation.
3. Parse, validate, and persist generated drafts through the same domain path used for manual plans.
4. Add corrective retry, timeout handling, cost/token limits, and clear source labels.
5. Test malformed output with fixtures; separately perform a live provider smoke test when credentials exist.

**Exit:** a real goal produces a valid editable draft, and provider failure leaves a usable manual path. Live verification status is recorded.

### Phase 4 — Solver and transparent proposal review

1. Implement typed solver input snapshots and the CP-SAT model in Section 9.
2. Add sequential objectives, time budgets, solver status, and reproducibility metadata.
3. Compare small cases against exhaustive enumeration; include a case where greedy matching loses coverage.
4. Persist match runs/proposals without creating assignments.
5. Show selected volunteers, loads, coverage gaps, preserved commitments, and factual explanations.

**Exit:** proposals satisfy all hard constraints, report uncertainty accurately, and cannot commit anyone by themselves.

### Phase 5 — Invitations, acceptance, and recovery

1. Add assignment and decline persistence with active-assignment uniqueness.
2. Implement organizer approval and volunteer responses as transactional, idempotent state transitions.
3. Reserve pending-invitation capacity and enforce capacity on every relevant mutation.
4. Add explicit withdrawal and conflicted capacity-change flows.
5. Invalidate stale proposals, generate repair proposals, and show before/after changes.
6. Add task start/completion rules based on predecessors and append-only activity.
7. Test race conditions, duplicate approvals, stale responses, and two simultaneous organizers.

**Exit:** the full two-user demonstration, including decline and recovery, works with persisted state and no silent reassignment.

### Phase 6 — Reliability, design, and real-user feedback

1. Finish responsive layouts, accessible controls, confirmations for consequential changes, and failure recovery.
2. Add request limits, safe error logging, provider configuration validation, and health/readiness endpoints.
3. Test fresh database migrations and repeatable demo seeding.
4. Ask a target user to complete the organizer or volunteer workflow; document observed friction and fixes without inventing feedback.
5. Measure solver latency and UI behavior on realistic small projects; state limits.

**Exit:** no dead core controls, no misleading demo claims, and the primary flow is understandable without narration.

### Phase 7 — Build and release platform artifacts

1. Deploy API and database with HTTPS, migrations, restricted origins, and backend-only secrets.
2. Export/deploy the web client independently of ChatGPT; configure SPA deep-link fallback and auth callbacks.
3. Build an Android preview artifact and test installation, authentication, invitation response, and reconnect.
4. Produce an iOS development/TestFlight artifact when signing/device access permits; test the same flow.
5. Bundle local client assets with Tauri, configure allowed capabilities and API origin, build Windows installer, and test it on a clean environment where possible.
6. Record platform versions, build IDs, artifact locations, and actual verification. Check authentication redirect/session security separately on each platform.
7. Prepare store metadata, privacy/data disclosures, account deletion, icons/screenshots, signing, reviewer access, and required platform testing before submission. Verify current requirements in official store documentation at release time.

**Exit:** delivered artifacts have evidence appropriate to their claimed platform. Store acceptance remains pending until confirmed by the store. Do not make paid account purchases or public store submissions without user authorization.

### Phase 8 — Hackathon submission and explanation

1. Write a reproducible README: prerequisites, environment variables, local startup, migrations, seed command, test commands, architecture, and limitations.
2. Prepare a 1–2 minute demonstration centered on community benefit and the repair workflow.
3. Create `docs/ai-disclosure.md` identifying coding assistants, generated code/design/content, live model use, human decisions, validation, and learning.
4. List dependencies, APIs, data sources, asset licenses, and any templates used.
5. Collect team names, demo/repository links, screenshots, and build evidence. Do not publish credentials or private contact data.
6. Check every required submission field and the actual prize eligibility terms.

**Exit:** all supplied submission requirements are covered, with honest evidence and no unsupported claims of production readiness or platform publication.

## 14. Local development contract

The commands below describe scripts to create during implementation. They do not exist yet and must not be presented as working until verified.

```text
pnpm install --frozen-lockfile          # after workspace and lockfile exist
uv sync --project services/api --frozen
pnpm db:start                          # documented local DB/auth prerequisites
pnpm db:migrate
pnpm demo                              # isolated demo server with fresh fixtures
pnpm demo:check                        # verify the demo through the real API
pnpm dev:api
pnpm dev:client                        # separate terminal
pnpm dev:desktop                       # requires Windows native prerequisites
pnpm typecheck
pnpm test
pnpm test:e2e
pnpm build:web
pnpm build:desktop
```

Provide environment examples separated by trust boundary:

- Client public configuration: API base URL, Supabase URL, publishable auth key.
- API secrets/config: database URL, auth issuer/audience/JWKS configuration, planning-provider credentials/model, allowed origins, solver limits.
- Release secrets: Expo/platform signing credentials and store access, managed outside source control.

On a phone, `localhost` refers to the phone. Document how a development device reaches the API over a reachable LAN address or secure tunnel. Production clients must use HTTPS. Document Android emulator and Windows loopback behavior rather than assuming one address works everywhere.

Use secure OS-backed session storage for native mobile and a verified desktop secure-storage approach; web must account for its browser session threat model. Do not copy a browser local-storage token scheme into every platform without review. Authentication redirects, deep links, expired sessions, and logout must work in packaged builds.

## 15. Test and verification plan

Tests must protect meaningful behavior, especially the solver, consent, authorization, and concurrency. Avoid tests that simply duplicate styling or mirror implementation statements.

### Domain and solver tests

- DAG acceptance and cycle/missing/self-reference rejection.
- All-skills eligibility, opt-in, unavailable volunteers, zero capacity, and declined pairs.
- Exact capacity boundary; pending and accepted reservations counted once.
- Completed effort remains charged to the window budget.
- Partial coverage and inconsistent fixed commitments reported distinctly.
- Greedy-trap fixture: a flexible volunteer is needed for a task only they can do; another eligible volunteer handles the shared-skill task.
- Accepted commitments remain unchanged during recovery.
- Tiny randomized instances match an exhaustive reference objective when the solver proves optimality.
- Every returned proposal independently passes a constraint checker, including time-limited feasible results.
- Honest status handling for feasible, optimal, unknown, invalid, and infeasible outcomes.

### API/integration tests

- Unauthorized reads/writes and role escalation attempts fail.
- Volunteer cannot accept someone else's invitation or invite themselves via an organizer-only route.
- Reload persists plan, membership, capacity, and assignment state.
- Concurrent invitations cannot overbook capacity or create two active assignments for a task.
- Stale match runs cannot be approved after relevant state changes.
- Retry does not duplicate invitations or activity events.
- Invalid plan approval and dependent-task premature start fail server-side.
- Provider failures and malformed model output do not corrupt projects.
- Migrations run successfully on a new database.

### User and platform tests

- Browser end-to-end flow uses two distinct identities and the real test API/database.
- At least one mobile native smoke test covers joining and responding to an invitation.
- Windows packaged smoke test covers launching local assets, auth, API connection, and a nested route.
- Verify keyboard, screen-reader labels, large text, loading/errors, and a narrow phone screen.
- Check refresh/reconnect and expired login; never imply successful writes while offline.

CI should install from lockfiles, typecheck the client, run meaningful Python/client tests, verify migrations/contracts, and export web assets. Run native/desktop builds in compatible environments. Keep deployment credentials out of untrusted pull-request workflows.

## 16. Canonical demo and success criteria

The public home page also offers a guest walkthrough at `/?demo=1`, with real skill eligibility and simulated volunteer and host actions. Keep guest activity isolated from live accounts and listings. Follow `docs/guided-experience.md` for first-use guidance and reminder behavior.

Use the isolated `pnpm demo` workflow in `docs/demo-script.md` for signup, recommendations, host recruitment, cancellation recovery, supplies, impact, and the task graph. Demo accounts and listings belong only to the temporary demo database.

Use “Host a free programming workshop for 30 students” as the primary fixture. Include curriculum, venue, learning materials, outreach, laptop preparation, room setup, delivery, and feedback, with realistic dependency edges and volunteer skill/capacity tradeoffs.

Suggested recording sequence:

1. State the real problem: willing people still need a feasible, agreed plan.
2. Show a goal becoming an editable graph; identify whether this recording uses live AI or a labeled fixture.
3. Show a second account opt in with skills and capacity.
4. Run matching and explain one skill constraint and one capacity constraint.
5. Organizer approves an invitation; volunteer accepts it.
6. Another volunteer declines; generate a repair and show the accepted assignment remains fixed.
7. Show the same project in a mobile or Windows build and name remaining limitations.

Record actual coverage, time to first approved plan, solver runtime, and commitments preserved if useful. Label seeded values as demo data. Never invent measurements or claim proven impact from a hypothetical scenario.

## 17. Working rules for future agents

1. Read this file and relevant existing code before editing. Follow the latest user scope; a documentation request is not blanket approval to implement or release the app.
2. Build in the phase order unless a concrete dependency or user instruction justifies a change. Prefer complete vertical behavior over disconnected screens.
3. Preserve user work, credentials, and project identity. Never commit secrets, modify unrelated files, or perform destructive resets.
4. Keep domain validation authoritative on the server. Clients improve usability but cannot enforce consent or security by themselves.
5. Never call templates AI, proposals commitments, effort allocation calendar scheduling, feasible solutions proven optima, or untested exports working platform releases.
6. Run checks appropriate to changes and report what actually passed. Keep live-provider, device, store, and deployment gaps explicit.
7. Update implementation status and setup documentation when behavior or prerequisites change. Keep generated contracts synchronized with the API.
8. Use small understandable modules and straightforward dependencies. Add abstractions to protect real boundaries, not to inflate the project.
9. Keep user-facing language concrete: goal, plan, task, people, invitation, commitment, and changes.
10. Disclose AI use and make the core algorithms explainable by the team. Originality comes from thoughtful decisions and working coordination behavior.

## 18. Official technical references

Checked while preparing this guide on November 1, 2026. Verify current versions and release requirements again when implementing. These sources support platform capabilities and solver semantics; the detailed product architecture above is a project decision, not a vendor guarantee.

- Expo native build setup: <https://docs.expo.dev/build/setup/>
- Expo web output modes and deployment: <https://docs.expo.dev/guides/publishing-websites/>
- Expo store submission workflow: <https://docs.expo.dev/deploy/submit-to-app-stores/>
- Tauri frontend/static asset expectations: <https://v2.tauri.app/start/frontend/>
- Tauri Windows/native prerequisites: <https://v2.tauri.app/start/prerequisites/>
- OR-Tools CP-SAT and solve statuses: <https://developers.google.com/optimization/cp/cp_solver/>
- Supabase token verification concepts: <https://supabase.com/docs/guides/auth/jwts>
- Supabase row-level security and privileged access: <https://supabase.com/docs/guides/database/postgres/row-level-security>

Native build infrastructure, signing identities, store accounts, review processes, and any applicable platform fees are external prerequisites. A shared codebase makes multi-platform delivery practical; it does not remove per-platform testing and release work.

## 19. Community niche expansion architecture

Follow `docs/FEATURE_PROGRESS_TRACKER.md` for the current master expansion implementation and remaining gates. Skill Missions, donation trips, pantry acceptance policies, kit recipes, and pantry campaigns extend the existing versioned project model. Equipment inventory uses private project containers with a separate neutral Equipment library projection. Preserve public giving triangles for requested goods and volunteer circles for work. Loan approvals update the asset reservation and its linked borrowing pledge atomically. Physical custody and disputed returns continue to reserve equipment until authorized resolution. Keep loan condition history private to the two organizations. The synthetic scenarios use the same application routes and stay inside their isolated sandbox database.

## 20. Competitive product expansion

The November 18 competitive strategy in `docs/COMPETITIVE_PRODUCT_STRATEGY.md` supersedes building the remaining niches in sequence. Use `docs/LOCALHANDS_PRODUCT_ROADMAP.md` for current priorities and `docs/product-expansion-delivery.md` for historical interfaces. Prioritize the connected Mission Control and organizer/volunteer operations journey, then deployment verification and a safe partner pilot. The strategy's 270 candidates are a screened backlog, including explicit deferrals and cuts.

`service_records.py` keeps attendance, pending claims, idempotency receipts, disputes, and append-only time-review history in private project `service_tracking`. Strip this field from general project responses. The existing `contributions` table remains the only verified-time ledger. Host approval and correction serialize on the recipient, recheck project revision and daily duration, and update one stable contribution key. Disputed minutes/attendance stop counting in points, rankings and current badge progress. Never grant credit for arrivals, scheduled duration, or pending claims. Existing private samples still earn no credit. Claims currently require a confirmed project role; unrelated off-platform hours and organization-wide staff administration remain deferred. Event-scoped delegation follows section 22.

`schedule.py` derives personal commitments and public-safe UTC calendar files from signups, accepted task assignments, hosting, and the independent donation trip window. `mission_control.py` recomputes coverage and verified progress from canonical sources. Pending invitations are not committed people; unreviewed pledges are not approved resources; goods in transit are not receipts. Respect private plan visibility, stale publications, disputed custody, and incomplete prerequisites. These projections must never become a second assignment, inventory, or verified-hours store.

## 21. Reviewed outcomes and event crews

`outcomes.py` stores private immutable `outcome_reviews` snapshots on the versioned project. A met outcome requires current, fully verified canonical requirements. Met and abandoned outcomes close new applications, pledges, recruitment and plan edits without canceling existing commitments or changing earned time. Partial outcomes stay open. Reopening a closed effort must be explicit. Later corrections or requirement changes flag the old review without rewriting its evidence. Public readers receive only the latest decision/reference and an explanation the host deliberately chose to share. Keep snapshot and review history out of generic project output. Lock equipment sources before the borrowing project when reviewing outcomes, following lending lock order.

`crews.py` stores private `event_crews` on the same project. Crews are limited to five independently opted-in people at dated public-venue events from reviewed organizations. Only accepted, unblocked friends receive invitations. Crew invitations and membership reserve no event places, add no project membership, and award no time. Each volunteer uses the existing role application, host approval and verification flow. Members deliberately share event-relative time windows; the common intersection is a planning aid rather than full calendar feasibility. Crew names, rosters and availability must not enter public activity, discovery, map, profile or ranking projections. Respect blocking and preserve individual commitments when someone leaves or closes a crew. The sandbox simulates friend and host turns through the same routes.

## 22. Event-scoped staff access

`event_staff.py` stores private `event_staff` invitation, consent, revocation and audit records on the existing revisioned project. Strip this field from general output. Only the owner invites existing participants or accepted unblocked friends to a reviewed organization’s dated public-venue event. Invitations grant no access until the recipient accepts, expire after seven days, and create neither membership nor volunteer commitments. Accepted access remains until revoked.

Keep `organizer` and generic private-project access owner/member based. Extend only enumerated event capabilities: coordinators can review ordinary role applications, attendance and hours, export reports and send participant announcements. They cannot manage staff, publish/edit the event, review specialist credentials/missions/deliveries, access private task plans or certify outcomes. They cannot award themselves or the owner time. Check-in helpers receive only a reduced roster projection and can mark attendance from one hour before start through six hours after end. Do not return private hour claims, contribution records, audit notes, contact profiles or exports to helpers. Attendance creates no credit. All time approval still uses the canonical ledger and records the actual verifier. Check capabilities before idempotency replay and revision-checked writes, so revocation cannot be bypassed by retries.

`EventStaff.web.tsx` provides owner invitations and a dedicated staff workspace reached through My community or Inbox. Do not reuse the full hosting or planning panel for delegates. The isolated sandbox offers fictional recipient/owner turns using the same routes. See `docs/event-staff-access.md`. Organization-wide roles, school acceptance, hosted rollout and real partner pilots remain separate release gates.

## 23. Preparation dependencies and resource impact

`preparation.py` references up to six published Skill Missions from the same reviewed organization through private revisioned `preparation_links` on a normal community goal/event. Strip these links/history/retry receipts from generic output. Require the owner's explicit consent to share public preparation title, reason and result. Recipients still use the original role/application/submission/review flows. Parent readiness derives accepted coverage and canonical verified deliverables from source projects, without copying contributions or adding source hours to parent totals. Private/unavailable/abandoned/stale sources remain blockers, with public title/ID redaction when not viewable. Only leaf Skill Missions can be sources; mission/help/sample/equipment parents are unsupported, so this bounded dependency layer cannot cycle.

An explicitly selected assembly prerequisite is enforced for both kit reservation and verification. Lock source projects before the parent and recheck parent revision. Protect assembly gates after reserved or verified allocations. Outcome snapshots include source references and revisions; later changes flag the original review. Keep legacy outcome hashes compatible when there are no preparation links. Do not add cross-organization access, automatic enrollment, copied hours or AI completion decisions.

Material alternatives recompute integer limiting-component capacity from received stock minus used and reserved components. Offers stay outside the baseline. Additional units can enable zero extra output when another component still limits the recipe. A smaller-target preview cannot go below already verified/reserved output, and changes no recipe, pledge, commitment or points. Adoption uses existing owner recipe editing rules. `CampaignJourney.web.tsx` joins these projections in Mission Control; `SchoolKits.web.tsx` keeps preparation blockers visible in assembly tools. The demo's connected forty-kit campaign uses fictional actor turns through the same routes. See `docs/mission-preparation-and-impact.md` for scope and verification. Cross-organization coordination, coalition-wide resource optimization, hosted rollout and real pilots remain separate work.


## 24. Combined contribution plans and meaningful outcome evidence

Follow `docs/implementation-status.md`. `contribution_plans.py` derives combined ingredient capacity and exact target-based shopping lists from canonical recipe/received/used/reserved quantities. These are conditional shared-pool previews; different donors' effects are not additive guarantees. At most twelve distinct requested components form a bundle. Alternatives keep their individual approval workflow. No preview edits stock, target, commitments or points.

The `pledge_bundle` community action reuses every ordinary pledge rule and saves all requested items in one revision-checked transaction or none. Check owner/private access, publication freshness, closure, consent, request quantities and current item policy. Serialize project writes and reject stale competing offers. Store caller-bound body digests and retry results in private `contribution_requests`, stripped from general responses. A successful retry returns the original result even if the original response was lost; different bodies cannot reuse the key. Recheck authorization before replay. Each ordinary pledge gets a shared `contribution_plan_id`, while independent withdrawal, host review, receipt and actual contribution credit remain canonical. No new inventory or credit ledger.

Mission Control keeps last-known projections visible during refresh, clears recovered errors and disables affected writes when readiness is unavailable. Outcome snapshots retain immutable source revisions for provenance; comparison uses meaningful source requirements/status/canonical evidence fingerprints so unrelated announcements do not stale an outcome. Preserve old snapshots through compatible comparisons rather than rewriting them. Do not expose source notes or raw work transcripts in fingerprints or public projections. The isolated fictional five-kit scenario uses the ordinary donor/receipt/assembly routes. Hosted rollout remains a separate verification gate.

## 25. November 20 roadmap parity (M1–M6)

Follow `docs/LOCALHANDS_PRODUCT_ROADMAP.md` and `docs/implementation-status.md`. Keep the SQL schema at `29` ORM tables; store versioned org intake catalogs (`org_qualifications.py`) and outside-service ledgers (`outside_service.py`) in internal sentinel containers excluded from `public_opportunity` and generic project queries. Enforce `check_in` staff `-1h` to `+6h` shift windows on all Arrival Station routes, 8-second screen clearing without leaking PII or unverified time, and `locality_fit` + frozen accepted commitments in multi-program recovery (`program_recovery.py`, `program_recovery_engine.py`) with `409 Conflict` revision checks on approval. Keep **Run this again** kit templates aligned with the canonical `{'recipes': [...], 'allocations': []}` schema (`outcomes.py`, `sandbox.py`), keep `PilotFeedback` gated on real eligible sessions, and keep `scripts/hosted_program_rehearsal.py` and `scripts/milestones-browser-check.mjs` clean on Windows process/temp-dir teardown.

## 26. Sparkathon submission build

Follow `docs/final-sprint.md` for release verification and `docs/devpost-submission.md` for submission materials. The judge guide is an entry point into the credential-free, cookie-isolated demo at `/demo?judge=1`; it uses fictional actor turns through the existing sandbox and must never use the ordinary production API. The Finder uses the public Discover query and its practical-fit rules, with conservative filtering for schedule windows, skills, credentials and held places. Keep the ordinary Discover query available.

Keep impact stories publicly readable only while the original publication and verified evidence are current. The standalone story exposes an allowlisted public projection. Unpublishing removes the card while preserving the private review and service ledger. Express hosting uses the ordinary opportunity creation route with an owner-bound request key. Keep creation digests out of public and generic project output. These additions use the existing schema.

The hosted main site rejects legacy synthetic sample sessions and clears their cookies without affecting real accounts. Real registration and sign-in belong on the main site. Hosted practice starts only after an explicit sandbox or judge-tour selection and remains on the demo API. The workspace tutorial is optional, read-only, and available from the main workspace and demos. Profile setup is independently optional.

Guided Demo and workspace tours share `TourOverlay.web.tsx`. Show animated straight green chevrons only after a guide starts. Bind each action to a stable `data-tour-id`, keep the target outlined during scrolling, and show its direction when it leaves the viewport. Allow scrolling while guarding unrelated controls. Advance action steps after the expected route or saved state appears, and offer End guide or End tour during active steps. The Tours menu offers Show me around, Find & Give Help, Host & Coordinate, and Advanced Community Tools. Show me around supports real accounts. The three specialized walkthroughs start in the Sandbox so their examples can use fictional records.


## 27. Resource map browser compatibility

The public resource map uses Leaflet image tiles, replacing the MapLibre WebGL canvas and cooperative-gesture veil. Preserve map pin grouping, selected request details, bounds-based discovery, attribution, tile retry and list recovery. The old MapLibre dependency/worker preparation remains for compatibility with earlier builds; it is no longer the active resource-map renderer. See `docs/implementation-status.md` for the November 25 map fix and provider policy.
