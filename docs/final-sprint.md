# Sparkathon final sprint

| Work | Existing implementation | Release decision |
| --- | --- | --- |
| Judge experience | `Sparkathon.web.tsx` is a narrated walkthrough. `Sandbox.web.tsx` and `sandbox.py` provide real isolated practice workflows. | Use the existing sandbox and guide judges through the real screens from a direct guest link. |
| Instant Help Finder | `community.py` and `community_domain.py` implement public search and practical fit. | Add a quick search mode and actionable cards using the existing publication and fit rules. |
| Contribution impact | `MissionControl.web.tsx`, `SchoolKits.web.tsx` and `ContributionPlanner.web.tsx` already compute and show resource scenarios. | Make the existing preview reachable from the campaign overview and distinguish confirmed role coverage from available seats. |
| Result sharing | `outcomes.py` and `ResultCard.web.tsx` publish host-reviewed cards. | Add a standalone public link with fresh publication and evidence checks. |
| Appreciation | `ServicePassport.web.tsx` already displays verified service. | Connect verified records to published outcomes and upcoming opportunities from the same host. |
| Express creation | `Workspace.web.tsx` owns the editor and save flow. | Simplify the ordinary create flow in place. |
| No matches | Discover and profile already have search filters and volunteer consent controls. | Offer remote search, the map and matching preferences. |
| Pilot | `docs/pilot-kit/` has the consent and pilot materials. | Record only actual observations from consenting participants. |
| Release | Existing demo, hosted rehearsal, test and audit commands. | Verify the local release before production rollout. |
| Devpost | Existing rules, demo script and disclosure. | Prepare copy and capture assets against checked features. |

The development checkout has installed dependencies. The pinned pnpm launcher could not reach the npm registry, so verification uses the installed project executables. Production serves the web and demo APIs on separate routes. SSH to the production host received a network permission denial from this environment.

## Implemented

- **F-01:** The homepage links to the six-chapter judge tour at `/demo?judge=1`. Launch uses the existing isolated sandbox API. The tour opens live map, role, contribution, recovery and Service Passport screens. Chapter navigation is in the URL. Fresh replay resets the current practice workspace.
- **F-02 and F-07:** The Finder uses the regular Discover publication guard, excludes full roles and unsupported credential requirements, checks recorded commitments, and uses the full advertised window for dated events. Donation results show quantities; empty results can open remote search, the map or matching preferences.
- **F-03:** Campaign overview links directly to the existing authoritative kit preview. Role cards in the campaign brief show how another confirmed person could affect staffing. Applications, projected stock, and verified results use separate labels.
- **F-04:** Approved cards can be copied as public story links. The standalone API omits participant and venue details and checks current publication and evidence. A host can unpublish a card without deleting the underlying review. Rich social-link previews are outside this release.
- **F-05:** Service Passport recognizes the latest eligible verified record and can link to a published result or an upcoming effort from the same host. It sends no messages.
- **F-06:** Ordinary event and goal creation has three steps. The final review can save privately or publish. Creation retries use an owner-bound request key. Existing Skill Mission, edit and practice template forms remain available.
- Locked badge previews and catalog tiles display the existing Lucide outline at 72% opacity. The outline has no circular background or clipping.

## Verification and release

- **Passed:** 154 backend tests, including Finder eligibility, fixed-duration and donation separation, express draft retries, public story privacy, stale evidence and unpublishing. The API demo rehearsal and 29-table release audit also passed. The sandbox APIs exercised their real isolated records. Windows test execution used in-process ASGI requests with a socket-free event-loop wakeup because the shell's loopback connection stalled.
- **Web:** TypeScript and Expo production export passed. The already deployed homepage and guest sandbox entry were checked in a rendered browser. The updated local browser preview timed out. The new tour, express form and badge visuals still need a rendered desktop and phone check in the release environment.
- **Production:** Deploy the same image to both the real web and isolated demo services. No SQL migration or environment change is required for this patch. Retain the previous tag and gateway configuration for rollback. Use [the existing deployment instructions](web-deployment.md). Verify the active gateway, health endpoints, homepage, direct judge link, two distinct guest sessions and normal real-account sign-in before using the judge link on Devpost.
- **Real pilot:** No consenting outside participant or real service outcome was available in this session. Use the [organizer checklist](pilot-kit/organizer-checklist.md), [consent explanation](pilot-kit/consent-explanation.md) and [pilot report template](pilot-kit/pilot-report-template.md) to capture observed results when participants are available.
- **Submission:** The [Devpost draft and recording plan](devpost-submission.md) are ready for team review. Team names, disclosure of pre-event assets, footage of the finished build and the final Devpost submission remain pending.

## Visitor access and beginner tutorial

The public site now presents separate **Create account**, **Sign in**, and **Demos** controls. The demos menu opens the 90-second judge tour, the free-form sandbox, the guided story, and the optional workspace tutorial. Example listings are read-only previews. Their controls open the demo menu without creating an account. The hosted API rejects legacy synthetic account sessions and expires the old cookie on the current-account request. The hosted sandbox accepts practice sessions only and never offers a real account form.

The eight-page workspace tutorial takes about five minutes. Users can jump to a topic, move back or forward, open the corresponding workspace page, or close it. It is available in the demo, after signup, in the sidebar, and in Settings. Profile setup is also optional. Neither begins automatically.

Use `scripts/visitor-browser-check.mjs` to verify guest access, demo navigation, sandbox exit, and the tutorial at desktop and 320-pixel widths. Enable its signup check only against an isolated local deployment.

The visitor access update passed 156 backend tests, the isolated demo rehearsal, and the release audit. Tests cover a legacy sample cookie, a real account also named Alex Morgan, a newly registered real account, and rejected account forms on the hosted demo API. TypeScript checks and web export passed. Production rollout and the visitor browser check on the new build are pending access to the deployment.


## November 25 experience revision — current behavior

The latest user direction supersedes the six-chapter judge-tour requirement. The public homepage offers `/demo?sandbox=1` and `/demo?demo=1`. The top-right Demos control and judge-tour UI are removed. Existing `?judge=1` links open the ordinary sandbox. The optional tutorial is available after account sign-in or sandbox entry as **Show me around**.

The sandbox opens without reloading the page or presenting a long instruction list. Its badge opens a compact scenario chooser. The tutorial visits Discover, Saved, Equipment, Map, Community priorities, Ideas, People, Results, My work, Schedule, Service Passport, Inbox, Impact, Badges, Leaderboard, Task planner and Settings. It highlights visible controls individually and advances when the visitor uses them or chooses to skip. An optional fictional pantry lesson covers the actual application, host approval, verification and Service Passport routes. Real-account tutorials identify real actions and link to the sandbox for fictional practice.

The resource map preloads its renderer while requests load, displays progress inside the map area, and offers a list fallback when map loading takes longer. Map tiles still depend on the external tile service. Public copy now describes community actions and fictional scenarios directly. The guided story remains available and emphasizes helping, connecting, coordinated plans and verified outcomes.

Validation: TypeScript and Expo production export passed. Rendered local QA covered public entry, direct sandbox startup/exit, compact scenario dialog, map and list, highlighted tutorial controls, page selection, and the complete fictional pantry flow at phone width. Browser error logs were empty in that rehearsal. Previous backend validation remains 156 passing tests plus demo rehearsal, two-account program rehearsal and release audit; no API or schema changes were made in this revision.

Release: client assets are deployed in `localhands:experience-20261125-r2` on the web service. Demo APIs retain their existing backend processes and sessions. The existing guarded demo routing and timer are unchanged. Rollback: set `LOCALHANDS_RELEASE=judge-polish-20261125` for `docker compose -f compose.yaml -f compose.ca.yaml up -d --no-build --no-deps web`, then restore that release value in `.env`. The prior image remains on the host.

Remaining submission work requires real people: consenting pilot observations, team roles and pre-event asset disclosures, recording/reviewing the video, and submitting Devpost. No pilot outcomes were invented. This browser rehearsal does not certify every control on every device or every accessibility mode.
