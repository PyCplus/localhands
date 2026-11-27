# LocalHands community platform — implementation plan

Historical reference. For current priorities and acceptance criteria, use the [LocalHands product roadmap](LOCALHANDS_PRODUCT_ROADMAP.md).

Written before implementing this expansion, November 1, 2026. This supplements AGENTS.md. The user's latest requirements now bring discovery, supplies, recognition, leaderboards, and announcements into scope.

## Outcome and vocabulary

The home screen becomes an opportunity browser, rather than dropping everyone into an empty task planner. A **community event** has a specific start date/time and timezone. An undated initiative is a **community goal**. A task is an individual piece of work inside either one. Existing user-created records are retained; QA-created/sample records stay private and are never presented as real public opportunities.

Keep the graph, optimizer, invitation consent, and preserved commitments available in a dedicated coordination workspace. New volunteer roles and supplies complement task coordination; they do not turn joining an event into an automatic task commitment.

## Implement in order

1. **Repair startup.** Reproduce available command failures, inspect port 8000, make the launcher independent of shell working-directory assumptions, detect an already-running LocalHands instance, explain missing dependencies, and offer one documented start command that builds the web client when needed. Preserve the database. Start and verify the actual app, not only the health endpoint.
2. **Add persistent domain records.** Introduce profile preferences, inbox messages, and a contribution ledger as separate SQLAlchemy tables. Extend existing revisioned project documents with date/time, timezone, location, publication state, descriptions/categories, roles, supply requests, signups, and pledges. New tables can be created without altering existing user/project columns. Supply an explicit migration/bootstrap script and verify existing records still load.
3. **Implement event/goal creation.** Require title, purpose, locality, and meaningful descriptions. Dates are optional but start/end must be paired, ordered, and timezone-aware when supplied. Roles include description, headcount, expected hours, and optional skills. Supplies include lending/donation, quantity, units, and fixed recognition points. Let hosts create/edit them, with protection for occupied roles or pledged supplies.
4. **Implement discovery and participation.** Show published real opportunities plus a clearly separated sample collection only when the user chooses to explore it. Search by title/category/city/state/country; filter dated events versus ongoing goals. Exact-radius filtering uses coordinates and Haversine distance; city text is never falsely treated as an exact radius search. Optional address is private and never included in public listings or leaderboards. No external geocoding calls transmit addresses in this iteration; use an offline locality catalog for supported places and accept explicit coordinates for other locations, with honest limitations.
5. **Implement roles and supplies.** Volunteers declare skills, request a role, and choose what to lend/donate. A role request requires all listed skills and available headcount; host confirmation reserves a place; volunteers can withdraw. Supply pledges reserve quantities; fulfillment is host-confirmed and cannot be credited twice. Joining or requesting a role is an explicit action. Hosts cannot pretend another real person consented.
6. **Add host tools and inbox.** Hosts see requested/confirmed roles, remaining supplies, and participants. Send in-app announcements to everyone, one or more roles, or explicitly selected actual participants. Resolve recipients on the server, prevent cross-event targeting, save delivery and announcement atomically with the revisioned project write, and expose an inbox only to the recipient. Support unread indicators, message detail, and marking read. This is in-app delivery only.
7. **Add trustworthy recognition.** Hosts confirm attendance/hours and supply fulfillment. Store idempotent contribution entries: one attendance/hour award per signup and one points award per fulfilled pledge. Requests and unfulfilled promises earn nothing. Count distinct attended community events/goals, total confirmed hours, and supply points. Prevent self-awards by hosts and exclude all sandbox activity from public scores. Give every profile badge progress with transparent thresholds. Leaderboards use confirmed ledger entries, public display name, and coarse locality only; provide global and locality-filtered views and an opt-out preference. Scores never depend on wealth estimates or invented financial values.
8. **Redesign the web experience.** Use a warm, legible forest/cream visual system, focused opportunity cards, an editable location selector, date/category filters, useful empty states, event detail with roles/supplies, a host dashboard, impact/badge progress, leaderboard tabs, and inbox. Show actual state and actionable controls, responsive on phones. Keep the deep planning tools behind a deliberate coordination action.
9. **Verify and document.** Run graph/solver regressions plus new separate-user tests for publication privacy, skill/headcount rules, pledge limits, targeted message privacy, confirmed rewards, replay protection, local/global rankings, private-address isolation, datetime validation, and startup behavior. Build/typecheck, inspect desktop and phone UI in the browser, verify the running backend/client together, and update status/README.

## Implementation boundaries

- Keep local accounts and SQLite working without cloud credentials, as previously authorized. PostgreSQL configuration remains possible; managed Supabase Auth is still future integration work.
- Extend the current transaction/revision mechanism. Host actions check ownership server-side. Volunteer actions derive identity from the authenticated session. Never trust a submitted user ID for authorship or awards.
- Optional address is collected only with explicit user entry. Store it in the private profile record, return only to that user, and never use it as a public venue. Public locality may be independently selected. Latitude/longitude are private search preferences; public opportunity venue coordinates belong to that event.
- Radius filtering is real only when both center and venue coordinates exist. Unsupported free-text localities still have exact textual discovery. Explain this in the location selector; do not fabricate distances or pretend geocoding is connected.
- Recognition is a lightweight participation system: community visits, confirmed hours, and fixed supply units/points. No money handling, valuations, competition prizes, or automatic credit for sample data.
- Sample cards, members, donations, and scores must be labeled sample data and isolated. Do not seed fabricated public users or populate real leaderboards with made-up totals.
- Existing plan APIs and constraints remain authoritative. Native packages, calendar-conflict scheduling, real email/push, live AI provider setup, and public hosting are not part of this expansion.

## Data and endpoints

- `UserProfile`: private address, city/region/country, optional center coordinates/radius, declared skills, leaderboard opt-in.
- Project extensions: `starts_at`, `ends_at`, `timezone`, `location`, `visibility`, `category`, `roles`, `supplies`, `role_signups`, `supply_pledges`, `announcements`.
- `InboxMessage`: recipient, sender, project, subject/body, created/read times.
- `Contribution`: user/project, unique source key, event credit, verified minutes, supply points, recorded by/time.
- `/v1/discover`: safe public summaries and locality/radius/category/type filtering.
- `/v1/profile`, `/v1/impact`, `/v1/leaderboard`, `/v1/inbox`: account-specific preferences, contribution progress, opt-in rankings, and private messages.
- `/v1/projects/{id}/community`: revisioned publication/edit, role signup/confirmation/withdrawal, pledge/cancel/fulfill, attendance confirmation, and targeted announcements.

## Definition of done

Two real local accounts can create/publish and discover a dated community event, request a skill-qualified role, pledge a supply, receive a targeted announcement, and receive host-confirmed credit exactly once. Undated work is called a community goal. Badge progress and rankings reflect actual confirmed contributions. Private addresses and messages stay private. Existing planning/optimization tests still pass. Startup serves the latest built app at port 8000, with repeat runs handled clearly. Any unverified external/platform capability remains documented rather than implied.
