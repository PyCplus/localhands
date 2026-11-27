# LocalHands

**Turn community goals into coordinated action.**

[Try the Guided Demo](https://localhands.ameliorateconditions.com/demo?demo=1&fresh=1) · [Open LocalHands](https://localhands.ameliorateconditions.com/) · [Read the product guide](docs/LOCALHANDS_COMPLETE_PRODUCT_GUIDE.md)

## For CSC Winter Sparkathon judges

The Guided Demo uses a fictional neighborhood and opens without an account. Request a pantry shift, simulate organizer approval, and then recover a garden workday after a volunteer cancels. LocalHands uses OR-Tools CP-SAT to propose an eligible replacement while preserving the rest of the team’s commitments. The organizer approves the invitation and the replacement chooses whether to accept. The demo finishes by recording verified service in the Service Passport.

- [Presenter walkthrough](docs/demo-script.md)
- [Volunteer matching source](services/api/app/recruitment_engine.py) and [program recovery source](services/api/app/program_recovery_engine.py)
- [AI-use disclosure](docs/ai-disclosure.md)
- [Product roadmap and research](docs/LOCALHANDS_PRODUCT_ROADMAP.md)

A working, web-first community coordination app: make a task dependency plan, bring volunteers together, propose skill/capacity-constrained matches, approve invitations, and recover when people decline. The interface is responsive on phones, tablets, and computers.

LocalHands provides community events, volunteer roles, requested supplies, personalized matching, and automatic replacement suggestions after cancellations. The configured local API uses Supabase PostgreSQL for shared persistence. A fresh checkout can use SQLite without cloud services. The regular app uses local password accounts. Signup, recovery, and opt-in notifications have been tested privately with Resend. See the [web deployment guide](docs/web-deployment.md) and [implementation status](docs/implementation-status.md).

## Run the app

The latest local product release includes Mission Control with host-reviewed outcomes, reusable organization intake orientations, Arrival Station & verified outside-service hours, multi-program CP-SAT recovery comparison, public **What worked** Result Cards with **Run this again** draft scaling, practical-fit Discover filters with inline host questions, private friend crews, **My hours & schedule**, printable/CSV Service Passports, and a host attendance/reporting roster. Mission Control also connects preparation Skill Missions to assembly prerequisites, previews single or combined ingredient impact, and gives donors an exact reviewed shopping list they can offer in one safe transaction. Each item keeps its normal receipt and withdrawal flow; offers earn no credit. Owners can also share event-specific coordinator or check-in access through recipient-approved invitations. Run `pnpm rehearse:hosted` for the reproducible multi-session rehearsal, and see the [delivery audit and roadmap](docs/product-expansion-delivery.md), [milestone guide](docs/LOCALHANDS_PRODUCT_ROADMAP.md), [staff access guide](docs/event-staff-access.md), and [current status](docs/implementation-status.md) for verified scope and production gates.

Prerequisites: Node 24, pnpm 11.25.0, Python 3.12, and uv 0.13.6. On Windows, the Python executable must have the Microsoft runtime dependencies needed by OR-Tools. Installation in this workspace used the bundled Python 3.12 interpreter.

From the repository root:

```powershell
pnpm setup:app
pnpm start
```

Open **http://localhost:8000**. The API serves the built web client and its own endpoints from the same origin. A development database `relaygraph.db` is created automatically and is ignored by source control. Keep that file if you want to preserve your accounts/projects.

`setup:app` creates or reuses the API environment and installs uv inside it, so uv does not need to be installed globally. On a fresh Windows machine it uses Python 3.12 through the Python launcher (or the available bundled runtime); Linux/macOS use `python3`. This machine already has dependencies installed. `pnpm start` rebuilds changed client source, starts the API with backend auto-reload, or prints the existing preview URL if LocalHands already owns port 8000. This avoids the Windows “only one usage of each socket address” error from starting a second copy. `pnpm dev:api` is an alias for the same launcher.

## Community goals, events, and contribution progress

### Normal signup and demonstration accounts

Run `pnpm demo` and choose **Open a sandbox** or visit [the free-play sandbox](http://127.0.0.1:8004/?sandbox=1). It gives you a disposable account and an optional checklist for volunteering, earning badges, ranking ideas, and hosting. The short guided story remains at `/?demo=1`, with a skill-matching tour at `/?demo=1&tour=skills`. To rehearse with separate accounts, use the sample sign-in picker on the [demo home page](http://127.0.0.1:8004/). See the [presenter walkthrough](docs/demo-script.md).

Choose **Join your community**, **Create an account**, or a hosting action to register. Enter your name, email, password, and confirmation. Skills, location/address/radius, and leaderboard visibility follow in a resumable optional setup flow. **Finish later** saves your current step; completed setup is not repeated on returning sign-in. No address or skill is required to create an account.

Create your named demo host/volunteer accounts through normal registration rather than private sample exploration. Use separate browser profiles/private windows or sign out when switching actors, since tabs share a login cookie. Accounts persist in the current database. They do not automatically become Supabase identities when a future project URL is added; plan an explicit migration if keeping these records.

Email verification and password-reset emails are not enabled locally. See [the hosted-account handoff](docs/account-workflow.md) for the project URL, public key, private database connection, hosting URL, email sender/SMTP setup, and migration decisions needed to finish that integration. Never paste private keys or passwords into chat.

- **Discover nearby** is the new home. Search by city, state/region, country, category, and dated event/ongoing goal. Published real opportunities are separate from the explicitly labeled sample collection.
- **Create a goal or event** lets a host define the purpose, optional dates/time, timezone, venue/locality, volunteer roles, optional required skills, and supplies to borrow or receive as donations. Garden, coding-workshop, and food-drive templates contain actual role and resource instructions.
- **Roles** allow explicit requests and host confirmation; **Supplies** allow quantity-limited pledges and host-confirmed fulfillment.
- **Hosting panel** manages role requests, records verified attendance/hours, confirms supplies, edits/publicizes the opportunity, and sends announcements to all participants, chosen roles, or selected people.
- **Inbox** is private to the recipient and supports unread/read messages. No email or push is sent.
- **My impact** shows distinct attended efforts, confirmed hours, supply points, earned badges, and progress. **Leaderboards** show local or global opt-in users with confirmed contributions only.
- Points: 5 per fulfilled supply unit, capped at 100 per person per opportunity across all pledges. Overall score: 25 per attended effort + 1 per 6 verified minutes + supply points. Hosts cannot self-award; samples earn nothing.
- Profile setup after registration includes optional private address, locality, skills, radius, and leaderboard visibility. Home addresses are never shown to hosts or rankings. Street-address geocoding is not connected: radius search uses a supported approximate city center, explicit coordinates, or an explicitly requested device location. Free-text city/region/country discovery works without coordinates.
- Existing task planning and optimization remain in **Coordination workspace**. Existing records are retained under **My community** and can be expanded with roles and supplies.

The pre-implementation guide for this expansion is [docs/community-platform-plan.md](docs/community-platform-plan.md). New database tables are added without changing existing user/project columns. `services/api/.venv/Scripts/python.exe scripts/migrate.py` on Windows (or the equivalent `.venv/bin/python` elsewhere) makes a SQLite backup and bootstraps the new tables. Backups are stored locally under ignored `.data/backups/` and must not be published.

For client editing with live refresh, run `pnpm dev:client` in a second terminal and open http://localhost:8081. Keep the API running on port 8000. API documentation is at http://localhost:8000/docs.

## Try the workflow

1. Select a card in the **Sample collection** on Discover nearby. This creates a private sandbox, not a real public event. Explore its roles, supplies, and hosting panel. For the original task-matching walkthrough, open **Coordination workspace** and its workshop sample.
2. Open tasks or **Review & edit tasks** to explore the plan and its dependencies.
3. Click **Approve plan**, then **Find matches**. The backend runs OR-Tools CP-SAT.
4. Review coverage, assigned people, effort, and explanations. **Approve invitations** creates pending invitations, not commitments.
5. In the sample workspace, **Simulate accept** demonstrates another volunteer's response. A **Decline** removes one invitation.
6. **Find fresh matches** generates a repair while fixing existing accepted work and pending invitations. Approve replacement invitations explicitly.
7. In a real project, participants must use their own accounts. Organizers cannot accept another real user's invitation.

Sample accounts have random, unrecoverable credentials and are intended for exploration only. Sign out and create a named account for ongoing work. Sample projects intentionally cannot accept real join-code users.

## Coordinate with another person

1. Create a regular account and a new project. Choose the workshop template or build a manual plan.
2. Click **Invite people** and share the project code with someone you trust.
3. In another browser profile/private window/device, create a separate account, select **Join a project**, and enter the code.
4. Set **My availability**: skills and total project hours.
5. Organizer approves the plan, finds matches, and approves invitations.
6. Volunteer sees their own invitations in **My commitments** and can accept or decline in the project's Assignments tab.

For phones on the same local network, visit `http://YOUR_COMPUTER_LAN_IP:8000`. The server listens on all interfaces. Device access also depends on the computer firewall and Wi-Fi isolation; those settings have not been changed automatically. Same-origin requests to that address are supported. Local HTTP is for development; publish behind HTTPS before using real credentials on an untrusted network. A localhost URL is not a public submission link.

## Verification

```powershell
pnpm typecheck
pnpm test
pnpm build:web
```

Backend tests cover graph errors, a greedy matching failure case, all-skills constraints, opt-in/declines, capacity reservations, completed effort, accepted-work preservation, randomized exhaustive comparison, separate-user permissions, stale revisions, duplicate approvals, dependent completion, logout, and cross-origin protection. See the status document for actual executed results and browser checks.

## Configuration

`.env.example` documents the supported variables. The API reads environment variables from the process; it does **not** automatically load a root `.env` file. Set values in your shell or hosting environment. Expo reads client public configuration according to its own environment workflow. Never put secrets in `EXPO_PUBLIC_*` values.

| Variable | Default / purpose |
| --- | --- |
| `DATABASE_URL` | `sqlite:///./relaygraph.db`; a `postgresql+psycopg://...` URL can select PostgreSQL. |
| `COOKIE_SECURE` | `false` locally. Set `true` behind production HTTPS. |
| `ALLOWED_ORIGINS` | Local client/API origins. Same-origin app requests are also allowed. |
| `PORT` | `8000` for the start script. |
| `AI_PLANNER_URL` | Optional server-side planning adapter endpoint. Unconfigured returns a useful setup message. |
| `AI_PLANNER_KEY` | Optional bearer credential sent only by the backend to that adapter. |
| `EXPO_PUBLIC_API_URL` | Optional separate API URL. Empty means same-origin in exported builds. |

### Live planner adapter contract

The future planning service receives:

```json
{"goal":"Host a free programming workshop","allowed_skills":["Programming","Teaching"],"max_tasks":20}
```

It must return `{"tasks":[...]}`. Each task needs `id`, `title`, `description`, integer `minutes` (15–2400), `skills` (supported labels), and `deps` (task IDs). The backend validates every plan and refuses cycles or unknown references. It preserves existing plans if the adapter fails. A manual plan and the clearly labeled workshop template work without a provider. A provider-specific adapter, model selection, corrective retries, and live provider verification are future work; an environment variable alone does not provide AI generation.

## Deploy later

The root `Dockerfile` builds the Expo web client and runs FastAPI in one container. This avoids cross-origin session configuration and keeps solver dependencies on the server. Use a service that supports a persistent Python container and HTTPS. A static-only host cannot run this API or the Python solver.

```text
docker build -t relaygraph .
docker run --rm -p 8000:8000 -e COOKIE_SECURE=false relaygraph
```

That command is a local disposable smoke run: its SQLite data disappears with the container. For durable hosting, configure a persistent database URL (for example, Supabase PostgreSQL), production secrets/origins, and HTTPS. The image defaults to secure cookies. Docker configuration is prepared but not verified in a built image during this iteration.

Before a public release: add managed authentication/account recovery and deletion, reviewed migrations, a durable database, distributed request limiting, production logging/monitoring, and live deployment verification. Test actual browser devices. Do not present the local development service as production-ready or claim an app store release.

## Artwork credit

The LocalHands handshake mark uses artwork by Twitter, Inc. and other Twemoji contributors. LocalHands removed the shadow layers, recolored the artwork in two greens, and placed it on a rounded tile. [Original Twemoji handshake](https://github.com/jdecked/twemoji/blob/main/assets/svg/1faf1-1f3fb-200d-1faf2-1f3fd.svg) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

## Layout

- `apps/client`: Expo Router entry, responsive web UI adapter, shared typed API client, and shared React Native `Workspace.tsx` (with practical-fit Discover filters and confirmed private check-in code display; full native feature parity remains tracked separately).
- `services/api/app`: FastAPI endpoints, local authentication, SQLAlchemy persistence, pure graph/optimization domain.
- `services/api/tests`: domain and API integration tests.
- `scripts`: portable development/test launcher.
- `docs`: architecture, solver explanation, demo script, AI disclosure, supplied rules, and implementation status.
- `experiments/static-prototype`: preserved early static experiment; not the application to run.

See [AGENTS.md](AGENTS.md) for the product contract and broader cross-platform roadmap. Coding and design assistance used in this repository is disclosed in [docs/ai-disclosure.md](docs/ai-disclosure.md).
