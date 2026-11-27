# Deploy LocalHands on the web

LocalHands uses one Docker image for the web service and the notification worker. The web service serves the browser app and API from one HTTPS origin. The worker uses the same database and handles email in the background.

## DigitalOcean deployment

The `localhands` Droplet runs Ubuntu 24.04 in SFO2. Its Basic plan has 1 vCPU, 2 GB of memory and 50 GB of storage. Both authoritative Namecheap DNS servers published the `localhands` A record pointing to the deployment host on November 21, 2026.

The public launch check verified HTTP redirects to HTTPS and both health endpoints returned OK. The production site reported PostgreSQL with its map and skill tables ready. A visitor opened the homepage, followed **Explore the sandbox**, and entered the isolated demo without credentials. The workspace displayed the pantry shift, library coding lab and garden workday.

The deployment lives in `/opt/localhands`. Both the production API and the notification worker mount the PostgreSQL certificate through `compose.ca.yaml`. Compose reads the current image tag from `LOCALHANDS_RELEASE` in the server's `.env`. Match that tag to the uploaded image before deploying. Docker and the containers start automatically after a reboot.

The November 21 polish release uses `localhands:polish-20261121-r2`. During the handover, the gateway sends new demo sessions to the updated replica and existing sessions to their original process. The host's `localhands-finish-polish2.timer` restores the ordinary single-replica route after the old four-hour session lifetime. For another rollout during that window, inspect the active gateway configuration and timer before changing the demo replica count.

```sh
docker load -i localhands.tar
docker compose -f compose.yaml -f compose.ca.yaml config --quiet
docker compose -f compose.yaml -f compose.ca.yaml up -d --no-build
docker compose -f compose.yaml -f compose.ca.yaml ps
```

Production retains existing password accounts and uses the private LocalHands PostgreSQL schema. The deployed notification worker connects to Resend with implicit TLS on port 2465. Credentials are stored in the private production environment file. The demo uses separate temporary storage. See the account guide before changing the authentication provider.

## Deploy this release

For a Linux host with Docker Compose, the [release stack](../infra/web/compose.yaml) serves real accounts at `https://localhands.ameliorateconditions.com/` and the account-free demo at `https://localhands.ameliorateconditions.com/demo`. Both use the same frontend. Demo workspaces have temporary SQLite storage and separate cookies scoped to `/demo/v1`.

1. Point the Namecheap **A** record named `localhands` at the host's public IPv4 address. Allow inbound TCP 80 and 443. Preserve the existing mail records under `updates`. Use this A record for the Compose option only.
2. Create `infra/web/production.env` privately on the host with the real web and worker settings below. Include the TLS-verified PostgreSQL `DATABASE_URL`, `DATABASE_SCHEMA=relaygraph` and the intended `AUTH_MODE`. If the database connection requires a custom CA, mount that public certificate read-only in both web and notifications and use its container path in the connection URL. Check the database migrations and account migration status before switching identity providers. The local rehearsal creates synthetic accounts and public test events. Use it only on a disposable staging database. Use controlled real inboxes for the production account check.
3. Run `docker compose -f infra/web/compose.yaml config --quiet` and `docker compose -f infra/web/compose.yaml up --build -d` from the repository root. Caddy obtains HTTPS certificates on the host. Keep its named volumes when rolling back. To preserve release images, set `LOCALHANDS_RELEASE` to a distinct release tag for each build. Roll back by restoring the matching source/config and using the prior tag with `up -d --no-build`.
4. Open the root and `/demo` on the same HTTPS site. Check `/v1/health` for PostgreSQL, secure cookies and a demo link of `/demo`. Check `/demo/v1/health` for SQLite and demo mode on. Start a real session, explore the demo in another tab, exit it and verify the original account is still signed in. Test signup, recovery and notification delivery with controlled inboxes before launch.

On managed hosting, route the public hostname to a gateway using the [same routes](../infra/web/Caddyfile). Set its upstreams to the private real and demo service addresses. Set `LOCALHANDS_SHARED_DEMO=1` on both services. The gateway serves the app shell at `/demo` and forwards `/demo/v1/*` to the demo service with the leading `/demo` stripped. Keep the demo on one instance because its temporary workspaces are process-local.

## Set up hosting and DNS

Use [the environment template](../infra/web/production.env.example) for web and worker settings. On a fresh database apply the [versioned SQL migrations](../infra/supabase/migrations) in filename order. On an existing database apply only outstanding migrations, including the service-record correction grant. The first migration creates the private schema. Running the standalone bootstrap as well would attempt to create it twice.

1. Use the root `Dockerfile`. On Koyeb, run the real and demo services on internal HTTP port `8000` behind the public gateway, each with a health check at `/v1/health`. Keep one instance running for the demo. Use the same Docker build for a private worker service with no exposed ports.
2. Add `localhands.ameliorateconditions.com` as a custom domain on the public gateway. In Namecheap Advanced DNS, use `localhands` as the host and copy the CNAME target from Koyeb. Wait for domain and HTTPS verification. The Resend records under `updates` are separate.
3. Set both services to use the Supabase session pooler and the private `relaygraph` schema. Set `DATABASE_URL` to the restricted application login’s TLS-verified SQLAlchemy connection string and `DATABASE_SCHEMA=relaygraph`. Check the applied migrations before either service starts. Use a hosting secret for the database URL.

See the [Koyeb Docker deployment guide](https://www.koyeb.com/docs/build-and-deploy) and [custom domain guide](https://www.koyeb.com/docs/run-and-scale/domains).

## Configure the web service

Set `COOKIE_SECURE=true` and `ALLOWED_ORIGINS=https://localhands.ameliorateconditions.com`. The bundled client uses the same origin as the API. The account and email deployment uses `LOCALHANDS_HACKATHON_DEMO=0`.

The LocalHands Supabase project has working custom SMTP and saved signup confirmation and recovery templates. After HTTPS is working, set the Supabase Auth Site URL to `https://localhands.ameliorateconditions.com`. Set `AUTH_MODE=supabase`, `SUPABASE_URL`, and `SUPABASE_PUBLISHABLE_KEY` on the web service when advancing to Supabase Auth. Keep the existing accounts protected during the cutover. Local password users need an explicit identity migration before that service switches to Supabase Auth. See the [account guide](account-workflow.md).

## Configure the worker and email

Run the worker from `/app` using this command or equivalent command and arguments in the host dashboard.

```sh
PYTHONPATH=services/api services/api/.venv/bin/python -m app.notification_worker
```

Set these variables on the web service and worker.

| Setting | Value |
| --- | --- |
| `NOTIFICATION_EMAIL_ENABLED` | `1` |
| `NOTIFICATION_APP_URL` | `https://localhands.ameliorateconditions.com` |
| `NOTIFICATION_SMTP_HOST` | `smtp.resend.com` |
| `NOTIFICATION_SMTP_PORT` | `587` |
| `NOTIFICATION_SMTP_SECURITY` | `starttls` |
| `NOTIFICATION_SMTP_USER` | `resend` |
| `NOTIFICATION_SMTP_FROM` | `localhands@updates.ameliorateconditions.com` |
| `NOTIFICATION_SMTP_PASSWORD` | The separate Resend notification key, stored as a hosting secret |

Verify the public app with a controlled account. Check signup confirmation, password reset, an opted-in direct-message alert, and a reminder for a dated event starting within 24 hours. Confirm that email links use the public HTTPS domain and disabling notifications stops future delivery. Use [Resend Emails](https://resend.com/emails) and the worker logs to diagnose failures.

## November 25 production release

Deployed the current client and API together as `localhands:release-20261125` to DigitalOcean. The production web service, notification worker, and new isolated demo process use the same image. The dependency lock matches the previously installed runtime. Existing hashed client assets remain available for open tabs.

Verification completed before rollout includes TypeScript, Expo web export, 156 backend tests in the release image, the release audit with 29 tables, and the isolated two-session program rehearsal. The rehearsal covered competing final-seat requests, replacement acceptance and verified service, and sandbox isolation.

Live HTTPS checks confirmed the real PostgreSQL API, separate SQLite demo API, configured SMTP worker, and exact equality between exported and deployed homepage HTML. The visitor browser check passed guest/account entry, read-only tutorial navigation, demo entry and exit, and 320-pixel layout.

New guest starts use the updated demo process. Existing sandbox cookies remain routed to the previous process during their remaining four-hour lifetime. The guarded `localhands-finish-release-20261125.timer` restores the single-demo route after four hours and fifteen minutes. The server retains the previous gateway configuration and release settings in dated backup files under `/opt/localhands`.

Real-account sign-in was checked at its public form. The two-account sign-in and persistence workflow ran against disposable release data. No existing real user's password was used. SMTP configuration and worker startup were checked, without sending a new test email. Live AI planning remains unconfigured.

Additional live browser verification passed at 1440- and 390-pixel widths. Two independent judge sessions received different fictional user IDs and populated neighbor lists. All six judge chapters opened, the sandbox controls opened, and demo cookies left the main `/v1/me` unauthenticated. The main-site sign-in form loaded successfully. Browser checks recorded no uncaught application errors.


## November 25 experience revision — current behavior

The latest user direction supersedes the six-chapter judge-tour requirement. The public homepage offers `/demo?sandbox=1` and `/demo?demo=1`. The top-right Demos control and judge-tour UI are removed. Existing `?judge=1` links open the ordinary sandbox. The optional tutorial is available after account sign-in or sandbox entry as **Show me around**.

The sandbox opens without reloading the page or presenting a long instruction list. Its badge opens a compact scenario chooser. The tutorial visits Discover, Saved, Equipment, Map, Community priorities, Ideas, People, Results, My work, Schedule, Service Passport, Inbox, Impact, Badges, Leaderboard, Task planner and Settings. It highlights visible controls individually and advances when the visitor uses them or chooses to skip. An optional fictional pantry lesson covers the actual application, host approval, verification and Service Passport routes. Real-account tutorials identify real actions and link to the sandbox for fictional practice.

The resource map preloads its renderer while requests load, displays progress inside the map area, and offers a list fallback when map loading takes longer. Map tiles still depend on the external tile service. Public copy now describes community actions and fictional scenarios directly. The guided story remains available and emphasizes helping, connecting, coordinated plans and verified outcomes.

Validation: TypeScript and Expo production export passed. Rendered local QA covered public entry, direct sandbox startup/exit, compact scenario dialog, map and list, highlighted tutorial controls, page selection, and the complete fictional pantry flow at phone width. Browser error logs were empty in that rehearsal. Previous backend validation remains 156 passing tests plus demo rehearsal, two-account program rehearsal and release audit; no API or schema changes were made in this revision.

Release: client assets are deployed in `localhands:experience-20261125-r2` on the web service. Demo APIs retain their existing backend processes and sessions. The existing guarded demo routing and timer are unchanged. Rollback: set `LOCALHANDS_RELEASE=judge-polish-20261125` for `docker compose -f compose.yaml -f compose.ca.yaml up -d --no-build --no-deps web`, then restore that release value in `.env`. The prior image remains on the host.

Remaining submission work requires real people: consenting pilot observations, team roles and pre-event asset disclosures, recording/reviewing the video, and submitting Devpost. No pilot outcomes were invented. This browser rehearsal does not certify every control on every device or every accessibility mode.


## November 25 map rendering fix

The Ctrl+scroll veil came from MapLibre cooperative gestures. It could cover the map repeatedly during ordinary scrolling. A fresh browser could render the old map, so that check alone did not reproduce all reported blank-map behavior. The previous loading-copy change did not fix that interaction or remove WebGL/worker compatibility risks.

`ResourceMapCanvas.web.tsx` now uses Leaflet 1.9.4 with raster image tiles from OSM France's humanitarian layer. The map no longer creates a WebGL canvas or cooperative gesture screen. Existing request grouping, map pins, selected-request details, bounds search, filters and permission rules remain in place. The production map stays public and retains visible OpenStreetMap, OSM France and HOT attribution. Tiles are requested for the visible map using normal browser caching; there is no offline or bulk download feature. Provider usage reference: https://www.openstreetmap.fr/usage/ . CARTO/Stadia were not selected because their production setup requires a key or registered domain. The OSM standard test returned blocked-placeholder images and was not shipped.

Tile delays expose Retry map and Browse the list. The list also has a way back to the map. Source dependency and type declarations are pinned in the pnpm lockfile. No API, account, database or gateway changes are included.

Validation: current TypeScript check and Expo export passed. Rendered local QA confirmed actual street imagery, loaded tile images, zero WebGL canvases, zero cooperative gesture overlays, five grouped map pins, zoom-in updating tiles, cluster selection, volunteer request details, keyboard panning and Search this area. The map fitted 390-pixel width with no horizontal overflow. Browser error logs were empty during these checks. Backend tests were not repeated for this rendering-only revision.

Deployment uses `localhands:map-fix-20261125` on the web service, inheriting the existing backend and retaining previous hashed assets for open tabs. Demo services and their existing session handover are unchanged. Roll back the web service with `LOCALHANDS_RELEASE=experience-20261125-r2 docker compose -f compose.yaml -f compose.ca.yaml up -d --no-build --no-deps web`, and restore that value in `/opt/localhands/.env`.

Live map-fix verification: the production homepage matches the export; production and demo health are OK. The hosted sandbox map visibly rendered street tiles and five grouped request pins. Twelve visible tile images loaded, aria-busy was false, no WebGL canvas or Ctrl+scroll overlay existed, and live zoom worked with no browser errors. Screenshot: outputs/localhands-map-fixed.jpg in the Codex task workspace.


## November 25 landing page, guided demo & interactive tutorial release

Deployed `localhands:landing-tutorial-20261125` to the `web` service on the deployment host, inheriting `localhands:map-fix-20261125` (preserving previously hashed client assets for open tabs) with the updated `apps/client/dist` export and `services/api/app/main.py` (`/landing-map.jpg` static asset route). Demo and notification services remain unchanged; `.env.before-landing-tutorial-20261125` is retained on the host.

Roll back the web service with `LOCALHANDS_RELEASE=map-fix-20261125 docker compose -f compose.yaml -f compose.ca.yaml up -d --no-build --no-deps web`, and restore `LOCALHANDS_RELEASE=map-fix-20261125` in `/opt/localhands/.env`.

Verification before and after rollout:
- Local: `pnpm test:tours` (6 passed), `pnpm typecheck` (0 errors), `pnpm build:web` (44 bundles), `node apps/desktop/scripts/prepare-dist.mjs` (74 files), `pnpm test` (156 passed), plus isolated local browser QA covering desktop (`1280x800`) & mobile (`375x812`) landing, registration welcome flow, clean logout back to landing, Sandbox banner alignment, interactive spotlight tour, and 6-step Guided Demo.
- Live (`https://localhands.ameliorateconditions.com/`): exact HTML parity with `apps/client/dist/index.html`, `HTTP 200` (`image/jpeg`) for `/landing-map.jpg`, healthy `/v1/health` (PostgreSQL + SMTP) and `/demo/v1/health` (SQLite), clean desktop & mobile landing with zero horizontal overflow, working `Create Free Account` modal, working 1-click Guided Demo (`/demo?demo=1&fresh=1` Steps 1–2 with 12 loaded OSM HOT tiles & 5 pins + clean Exit), and working 1-click Sandbox (`/demo?sandbox=1` + interactive spotlight tour + clean Exit) with 0 console errors and 0 404/5xx errors.

## November 25 landing specification follow-up

Current web image: `localhands:landing-entry-20261125-r2`, based on `localhands:landing-tutorial-20261125` with the updated frontend export layered over its existing files. Old hashed bundles remain available. Demo and notification containers were not restarted. The deployment retained `.env.before-landing-entry-20261125-r2` and automatically checked web health before recording the new release.

Live verification passed exact HTML parity, both health endpoints, seven desktop/tablet/phone and light/dark layout checks, signup/sign-in form entry, keyboard dialog focus and navigation, and isolated Guided Demo/Sandbox/map-preview entry and exit. See `docs/landing-tutorial-delivery.md` for scope.

Rollback: set `LOCALHANDS_RELEASE=landing-tutorial-20261125` when running `docker compose -f compose.yaml -f compose.ca.yaml up -d --no-build --no-deps web`, then restore that release value in `/opt/localhands/.env`. The previous image is retained.

## November 25 light-first entry correction

Current web image: `localhands:light-entry-20261125`, inheriting `localhands:landing-entry-20261125-r2`. Landing is always light; first-time and anonymous workspace visits default to light. Saved account dark preferences apply within the workspace. No backend, schema, demo-service or notification-service changes.

Verification: TypeScript and web export passed; seven live landing viewport/device-theme combinations passed with explicit assertions for light root theme and background. Live HTML exactly matches the export and both health endpoints are OK. Local account testing confirmed saved dark mode remains available after leaving the landing page and survives reload.

Rollback: run `LOCALHANDS_RELEASE=landing-entry-20261125-r2 docker compose -f compose.yaml -f compose.ca.yaml up -d --no-build --no-deps web`, then restore that value in `/opt/localhands/.env`. Backup: `.env.before-light-entry-20261125`.

## November 25 single-column landing release

The production web container runs `localhands:landing-single-column-20261125`, built by layering the current Expo export over `localhands:light-entry-20261125`. The release retains earlier hashed assets for open tabs. The demo API, notification worker, and HTTPS gateway continued running during the rollout.

Public HTTPS responses for the homepage and demo shell matched the exported HTML byte for byte. The social preview image also matched its exported bytes. The production and demo health endpoints reported OK with secure cookies. Ten live Chromium viewport and theme combinations verified the centered layout, the default light theme, the saved dark theme, keyboard navigation and dialog focus, signup after refresh, and the login form. The public map opened anonymously. Guided Demo advanced to its second step, Sandbox and its map opened, and all three fictional entry paths preserved account isolation and exited back to the homepage. Production signup and sign-in were checked through the forms without submitting real credentials.

Rollback from `/opt/localhands` uses `LOCALHANDS_RELEASE=light-entry-20261125 docker compose -f compose.yaml -f compose.ca.yaml up -d --no-build --no-deps web`. Restore `/opt/localhands/.env.before-landing-single-column-20261125` as `/opt/localhands/.env` to persist that release selection. Both images are retained.

## November 25 landing map and mission typography update

The production web container runs `localhands:landing-neighborhood-20261125`, layered over `localhands:landing-single-column-20261125`. The landing page uses self-hosted Alegreya Sans for the mission and headings. The static map comes from a capture of the fictional Claremont sandbox, with a 2080 × 1040 desktop image and a closer 880 × 660 crop for phones. The preview retains its fictional label, map attribution, and public and sandbox map links.

The web build, TypeScript check, and ten local Chromium layout and theme checks passed. Public HTTPS hashes matched for both entry shells, both map images, and both font files. Production and demo health checks reported OK. Ten live Chromium checks confirmed the new font and appropriate map image at each viewport. Guided Demo, Sandbox, the Sandbox map, and the public map passed live entry checks.

To roll back from `/opt/localhands`, run `LOCALHANDS_RELEASE=landing-single-column-20261125 docker compose -f compose.yaml -f compose.ca.yaml up -d --no-build --no-deps web`. Restore `/opt/localhands/.env.before-landing-neighborhood-20261125` as `/opt/localhands/.env` to persist that release selection.

## November 26 Guided Demo and tour arrows release

The production web container runs `localhands:guided-tours-20261126`, built by layering the Expo export onto `localhands:landing-neighborhood-20261125`. The release retains prior hashed assets. The demo API, notification worker, and gateway continued running during rollout.

The public homepage and demo shell matched the local export byte for byte. Both health endpoints returned OK with secure cookies. Live Chromium completed the Guided Demo from the public homepage through replacement acceptance and verified service. In a phone viewport with touch and reduced motion enabled, it verified the four-choice menu and completed Show me around, including pause, resume, and the Resource map List step. The fictional session authenticated only with the demo API.

To roll back from `/opt/localhands`, run `LOCALHANDS_RELEASE=landing-neighborhood-20261125 docker compose -f compose.yaml -f compose.ca.yaml up -d --no-build --no-deps web`. Restore `/opt/localhands/.env.before-guided-tours-20261126` as `/opt/localhands/.env` to persist the earlier release selection.

## November 26 guided-tour interaction correction

The web service runs `localhands:guided-tours-20261126-r2`, layered onto `localhands:guided-tours-20261126`. The public homepage and demo shell match the exported HTML. The production and isolated demo health endpoints returned OK.

Live Chromium verified the landing page, offscreen directions, cursor tracking, blocked unrelated clicks, keyboard focus via Go to highlight, the full Guided Demo, and Show me around at a phone viewport with touch and reduced motion. Local checks also completed all three specialized Sandbox tours and verified touch swipes while guided mode was active.

To roll back from `/opt/localhands`, run `LOCALHANDS_RELEASE=guided-tours-20261126 docker compose -f compose.yaml -f compose.ca.yaml up -d --no-build --no-deps web`. Restore `/opt/localhands/.env.before-guided-tours-20261126-r2` as `/opt/localhands/.env` to persist that selection.

## November 26 replacement explanation and spotlight alignment

The public web image is `localhands:guided-tours-20261126-r5`. It adds the three-sentence replacement explanation to the Guided Demo and Advanced Community Tools tour. The shared guide draws one outline from the rendered control's bounds, tracks moving controls during transitions, and restores the target when late-loading panels move it before the visitor starts scrolling. It clips the spotlight to the browser's visible viewport and waits for the next step before offering a navigation cue. The mobile planner keeps wide content within its screen during entry.

Both HTTPS shells matched the build byte for byte, and production and demo health checks passed. To roll back from `/opt/localhands`, run `LOCALHANDS_RELEASE=guided-tours-20261126-r2 docker compose -f compose.yaml -f compose.ca.yaml up -d --no-build --no-deps web`. Restore `/opt/localhands/.env.before-guided-tours-20261126-r3` as `/opt/localhands/.env` to persist the earlier release selection.

## November 27 smoother guided navigation

The public web image is `localhands:guided-scroll-20261127`, layered onto `localhands:guided-tours-20261126-r5`. The Guided Demo shows a one-time entrance while the fictional workspace starts and the pantry highlight is positioned. Later guided steps keep the workspace visible and scroll to offscreen controls after the destination layout settles. The spotlight tracks the control, and reduced-motion mode positions it immediately. Ordinary menu navigation keeps its existing scroll behavior.

TypeScript, the web export, all seven tour contract tests, and local browser checks passed. Live Chromium completed the desktop Guided Demo and the mobile Show me around tour, including the mobile Planner transition and the Advanced Community Tools recovery step. Both public entry shells matched the export and both health checks passed.

To roll back from `/opt/localhands`, run `LOCALHANDS_RELEASE=guided-tours-20261126-r5 docker compose -f compose.yaml -f compose.ca.yaml up -d --no-build --no-deps web`. Restore `/opt/localhands/.env.before-guided-scroll-20261127` as `/opt/localhands/.env` to persist that release selection.
