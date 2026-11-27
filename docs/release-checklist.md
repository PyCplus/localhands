# Before the hackathon handoff

The community-platform expansion plan is in `community-platform-plan.md`, supplemented by [implementation-status.md](implementation-status.md) and [FEATURE_PROGRESS_TRACKER.md](FEATURE_PROGRESS_TRACKER.md). Current local verification covers 139 backend tests (`pnpm test`), `pnpm typecheck`, production web export (`pnpm build:web`), desktop dist preparation (`node apps/desktop/scripts/prepare-dist.mjs`), `pnpm demo:check`, `pnpm release:audit` (29 ORM tables), and multi-viewport Chrome/Safari-ergonomics browser QA (`1440x900`, `1280x800`, `390x844`, `375x667` in Light & Dark themes). Address geocoding, live partner pilots, hosted SMTP/database rollout, and compiled iOS/Android/Windows binary builds remain release work. Use `pnpm setup:app` then `pnpm start`; repeated starts reuse the existing local server.

- [x] Responsive local web app and shared API/database.
- [x] Manual and labeled template plans, graph editing, approval, and task details.
- [x] Real constraint solver and reviewable assignment proposals.
- [x] Invitation/acceptance/decline/recovery flow, including preserved work.
- [x] Separate-user permissions and concurrent-write tests.
- [x] TypeScript check, production web export, and browser QA.
- [x] Demo instructions, source, AI disclosure draft, and supplied rules preserved.
- [ ] Connect the team's cloud identity/database services and implement migrations/recovery/deletion.
- [ ] Configure and verify a live planning provider, if claiming AI planning.
- [ ] Deploy the complete backend and client over HTTPS and test from outside the local network.
- [ ] Verify on actual phone/tablet browsers and record the final demo.
- [ ] Fill in team names, deadline, eligibility opt-in/terms, technology list, and submission URL.
- [ ] Review AI disclosure and ensure the team can explain the graph and optimization model.

Native mobile/desktop packages are future milestones, not required to describe this iteration as a working web app. Do not claim App Store/Play/Windows installer distribution until built and verified.
