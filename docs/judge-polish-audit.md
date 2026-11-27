# Judge-readiness audit — November 25, 2026

The supplied final sprint plan is an acceptance checklist. Existing source and observed production behavior determine implementation status. The current site already contains F-01 through F-07; this pass improves those paths and verifies them rather than replacing their domain rules.

| Package | Existing code | Observed gap / scope for this pass |
| --- | --- | --- |
| F-01 | `JudgeGuide.web.tsx`, `Workspace.web.tsx`, isolated sandbox routes | Chapter navigation can disappear when scrolling; skipped volunteer steps leave verification without a next action. Add compact persistent navigation, explicit state feedback and recovery links. |
| F-02 / F-07 | `QuickHelp.web.tsx`, public Discover eligibility | Explain the matching evidence, unknown details and how to widen empty results. Preserve server eligibility. |
| F-03 | `ContributionPlanner.web.tsx`, kit preview and campaign brief | Keep the authoritative calculator; make the judge instruction lead directly to it. Verify zero-gain and combined-input behavior using existing tests. |
| F-04 | `ResultCard.web.tsx`, public outcome projection | Recheck current evidence/privacy regression coverage. No new sharing model. |
| F-05 | `ServicePassport.web.tsx` | Verify through the same fictional host-review flow. No messages sent. |
| F-06 | Existing three-step editor in `Workspace.web.tsx` | Check validation, draft and review navigation. No replacement event engine. |
| F-08 | Existing pilot kit | Requires actual consenting people. No pilot or impact claim will be fabricated. |
| F-09 | Existing release test suite, export and deployment | Run backend checks, build, and rendered browser QA. Retain current image and demo-session routing for rollback. |
| F-10 | Existing Devpost draft and disclosure | Refresh tested links and evidence; list team-supplied disclosures and recording still needed. |

## Implementation plan and boundaries

1. Polish the public hero in `Neighborhood.web.tsx` and its wiring in `Workspace.web.tsx`: put purpose, help, demo and hosting in one clear hierarchy.
2. Improve `JudgeGuide.web.tsx` and `final-sprint.css` with a small sticky chapter rail, explicit next actions and truthful practice progress. Keep each mutation deliberate and sandbox-scoped.
3. Improve `QuickHelp.web.tsx` result reasons, pending state and empty-result recovery using existing response fields.
4. Inspect rendered real pages, run existing behavioral tests and production export, then release through the existing Docker/Caddy deployment.

No schema, authentication, account-permission, solver, notification or external-publication changes are planned. Main risks are small-screen layout, scroll/focus behavior and disrupting active temporary demo sessions. Back up touched source files, preserve the old image, and retain routing for existing demo cookies during deployment.

## Baseline

- TypeScript passed on the existing checkout.
- Production homepage, anonymous demo start and map were rendered in the browser.
- The deployed image is `localhands:release-20261125`; real and demo services remain separate.
- The checkout has no tracked application baseline or configured Git remote; preserve original files separately and do not overwrite unrelated work.
- Backend suite is running; final results will be recorded below.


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
