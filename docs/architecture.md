# Architecture

The current discovery/event layer is implemented in `services/api/app/community.py` and `community_domain.py`, with a dedicated typed web UI/API adapter. It extends the earlier project snapshot model rather than replacing the planner. SQLAlchemy tables `user_profiles`, `inbox_messages`, and `contributions` hold private preferences, recipient-specific communications, and unique-source verified contribution entries. Role/supply state remains in the revisioned community document. Sending messages or awarding credit and updating that document happen in the same database transaction.

Discovery emits safe summaries only; it omits membership rosters, join codes, private addresses, and messages. Profiles are returned only to their owner. Shared activity records announcement delivery counts rather than message bodies or targeted recipients. Leaderboards expose opted-in display names and coarse locality only.

Confirmed/attended role effort is included as a fixed capacity reservation in the task solver. Host confirmation and attendance verification also check the same contribution budget. No calendar-conflict feasibility is implied by event timestamps.

```text
Expo web client (phone / tablet / desktop browser)
       | same-origin JSON + HttpOnly session cookie
FastAPI authorization and revision-checked domain operations
       |                         |
SQLAlchemy database         OR-Tools CP-SAT
       |                         |
SQLite locally             proposal only
PostgreSQL configurable          |
                        organizer-approved invitation
                                 |
                        volunteer accepts or declines
```

All meaningful project state is stored on the server. The client never chooses another real user's identity or commits assignments directly. Requests authenticate a database session, check project membership and organizer ownership where applicable, and apply a domain action to a copied snapshot. The database updates the document only if its revision still matches. A conflicting write returns 409 and the client refetches shared state.

The solver runs in a synchronous FastAPI route, which FastAPI executes in a worker thread rather than blocking its async event loop. Projects are bounded to 20 tasks/members. Solver stages share a five-second budget. A match run includes the expected post-save revision; subsequent participation/assignment changes invalidate it. Approval accepts only tasks in that current proposal.

The local account adapter uses scrypt and server-stored opaque session hashes with seven-day expiry. Cookies are HttpOnly, SameSite=Lax, and configurable Secure. This keeps tokens out of JavaScript. Registration/login and expensive operations have process-local rate limits; distributed limits and managed identity are production follow-ups. API membership checks are explicit; no Supabase RLS protection is assumed.

The user authorized deferring backend service setup. The API can connect to PostgreSQL, but this iteration has not tested hosted PostgreSQL or Supabase Auth. The planning endpoint is a documented adapter boundary and fails clearly when unconfigured. Template/manual sources are never labeled live AI.

Web UI code uses Expo's platform adapter resolution. Keep the typed API and graph/solver concepts portable when adding React Native screens. No Python runtime belongs in mobile or desktop bundles. See AGENTS.md for future Tauri packaging.
