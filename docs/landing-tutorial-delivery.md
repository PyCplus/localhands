# Landing and tutorial implementation — November 25

The user requested implementation of the supplied landing/tutorial specification. Its proposed file names and timings are design guidance; source and observed application behavior remain the implementation baseline.

| Area | Existing behavior | Implementation |
|---|---|---|
| Public entry | Anonymous Discover workspace with hero | Dedicated landing component; explicit browse route, three choices and real auth links |
| Identity | Main and demo API paths and cookies separated | Preserve boundary; clear labels, explicit exit/reset, fresh-session checks |
| Guided story | Standalone pantry narrative | Connect short guided route to existing sandbox pages and actor turns |
| Tutorial | Visible-control scanner, no persistence | Stable anchor registry, bounded target resolution, spotlight, canonical action completion, versioned per-user/session progress |
| Deep dives | Scenario chooser and advanced working pages | Searchable 15-topic library and curated page/scenario sequences; role-aware alternatives |
| Onboarding | Optional profile setup | Welcome choices, optional tour, privacy controls retained |
| Verification | Existing API tests, rehearsal, build and browser QA | Focused tour logic checks plus existing auth/isolation regressions, build and rendered matrix |

Files: new Landing.web.tsx / landing.css, tour registry/controller/styles; Workspace.web.tsx wiring; stable anchors in Discover, Map, Mission Control, Planner, service, social and settings components; Sandbox.web.tsx scenario and reset controls. No new auth or database model. Existing business mutations and permissions remain authoritative.

Risks: route/target timing, mobile sidebar and tooltip placement, multiple overlays, stale resumable steps. Address with bounded observation, unavailable-target recovery, overlay priority, session-scoped progress and old asset retention.

## Landing review and live refinement

The follow-up request was specifically to fix the landing page against the supplied specification. The existing landing, guided story and tutorial systems were retained. This refinement changes `Landing.web.tsx`, `landing.css`, and adds `scripts/landing-browser-check.mjs`.

- The Guided Demo remains the primary hero action. Header registration is subordinate, alongside Log In; all three hero choices remain visible before the product preview on phones.
- Tablet navigation now has the same accessible expandable menu as phones, rather than hiding the section links. Escape closes it and restores focus to the menu button.
- The genuine application map screenshot retains its full aspect ratio, has linked map attribution, and opens the isolated sandbox map. Duplicate overlaid map legends were removed.
- Privacy/About dialogs trap keyboard focus, close with Escape, restore the triggering control's focus, and prevent background scrolling.
- Guided story duration is described as six steps rather than an unmeasured 90-second promise. Sandbox copy describes supported practice exploration rather than promising every possible feature.

Validation: TypeScript and production export passed; six tour contract tests passed. The new browser check passed locally and live at seven viewport/theme combinations: 1440 light, 1366 dark, 900 light, 768 dark, 375 light/dark, and 320 light. Checks cover reduced motion, hero choices fitting the first screen, anonymous identity, image loading, signup/sign-in form entry, menu navigation, no horizontal overflow, and dialog focus. These read-only checks created no account or demo session. Separate live tests explicitly entered Guided Demo, Sandbox, and the map-preview sandbox, then exited each; demo `/me` returned 200 while production `/me` remained 401. Guided story steps one and two were exercised. The complete multi-actor story and full tour were not rerun in this refinement.

Deployment: `localhands:landing-entry-20261125-r2` on the web service. The live HTML exactly matches the local export; production and demo health return 200/ok. Existing backend, demo and notification processes are retained. Browser screenshots are in `.data/landing-qa/live/`. No new SQL migration, account, email delivery or provider configuration is included.

## Light-first entry correction

The public landing page always uses light mode, including for signed-in members with a saved dark preference. Anonymous and first-time workspace visits also default to light, regardless of device appearance. Inside the workspace, Settings can explicitly select dark mode; that existing account preference is preserved. The operating system no longer chooses the initial app theme. Landing CSS does not contain dark overrides and sets a light native-control color scheme.

Local verification passed TypeScript, export, all seven landing browser variants (now asserting light rendering even on dark-mode devices), and an isolated account check: opt into dark in Settings, return to the light landing, open the workspace again in dark, and reload with dark retained. The account check used only a disposable local database.

## Centered mission and saved appearance

The Visual Identity guide supersedes the always-light landing behavior recorded above. The official mark, approved mission copy, and three entry choices are centered above the fictional Resource Map preview. The four-stage explanation, canonical mission, and fictional pantry example connect discovery with coordination and verified results.

The theme precedence is the current account's saved setting, the last real-account theme remembered by the browser, then light. The browser applies its remembered theme before the web app renders. The settings response identifies a saved choice so a new account can inherit the browser theme without a database migration. Sandbox settings stay with their fictional accounts and never update the browser preference used on the main site.

Local Chromium checks covered eight viewport and theme combinations from 320px to 1440px, initial appearance before the web bundle loads, keyboard focus, and reduced motion. The public browse and map links, new-account registration, sign-in, both demo entry and exit paths, and theme changes were exercised against disposable local databases.
