# Milestone M8 — Cross-Platform Parity & Distribution Audit

**Product:** LocalHands  
**Scope:** Shared React Native client (`apps/client/src/Workspace.tsx`), Expo SPA export (`web.output: "single"`), Windows Tauri 2 wrapper (`apps/desktop/`), and honest release-gate reporting.

## 1. Platform Matrix

| Platform | Implementation Source | Configuration / Build Pipeline | Current Status on Host | Remaining Release Gate |
| --- | --- | --- | --- | --- |
| **Web** | `apps/client/src/Workspace.web.tsx` + feature modules | `pnpm build:web` (Expo Metro SPA -> `apps/client/dist`) | Implemented and verified in local isolated browser tests | Hosted production TLS deployment and external email delivery (Supabase/SMTP) |
| **Shared Mobile (iOS / Android)** | `apps/client/src/Workspace.tsx` + `apps/client/src/api.ts` | `apps/client/app.json` (`expo`, `expo-router`, scheme `localhands`) | Shared React Native UI implemented (Auth + API server URL, Discover, Opportunity Detail, Mission Control readiness, Role request/withdraw, Waitlist accept/decline/join/leave, My Work, Inbox, Pending Role Invitations Accept/Decline) and strict TypeScript checked (`pnpm typecheck`) | Native EAS/Xcode/Android SDK build and device/emulator E2E workflow test (`adb`/`java` not installed on this Windows host; Xcode requires macOS) |
| **Windows Desktop** | `apps/desktop/src-tauri/*`, `apps/desktop/scripts/prepare-dist.mjs`, `apps/desktop/package.json` | Tauri 2 (`identifier: "org.localhands.desktop"`, `frontendDist: "../dist"`, NSIS/MSI bundle targets) | Tauri 2 crate, capability config, CSP, and static-bundle staging script created | Compiled `.msi` / `.exe` build + install/launch verification (`cargo`/`rustc` Rust toolchain missing on host; Windows app icon assets still required before `tauri build`) |

## 2. Shared React Native Client (`apps/client/src/Workspace.tsx`) Parity Summary

Implemented without installing extra workspace dependencies or touching `pnpm-lock.yaml`:

- **Session & Runtime API Host Configuration (`apps/client/src/api.ts`)**: Added `getApiBase()` and `setApiBase()` while preserving same-origin/dev-proxy defaults on web. Allows mobile preview/native users to point to any HTTPS API server URL cleanly from the sign-in screen.
- **Account & Session Flow**: Sign in (`POST /v1/auth/login`), Create account (`POST /v1/auth/register`), session restore (`GET /v1/me`), and Sign out (`POST /v1/auth/logout`).
- **Discover & Search**: Text search (`q`) + category chip filtering across all 6 categories (`GET /v1/discover`), pull-to-refresh via `RefreshControl`, explicit error/empty states.
- **Opportunity Detail, Mission Control & Roles**: Loads `GET /v1/projects/{pid}/community`, `GET /v1/projects/{pid}/mission-control`, and `GET /v1/projects/{pid}/waitlist`. Supports volunteering (`request_role`), withdrawing (`withdraw_role`), waitlist participation (`join`, `leave`, `accept_offer`, `decline_offer`), and organizer actions (`confirm_role` and targeted in-app `announce`).
- **My Work & Inbox Offers**: Displays active/owned projects (`GET /v1/projects`), verified totals (`GET /v1/impact`), pending consent-gated role invitations (`GET /v1/role-invitations` with `accept_role_invite` / `decline_role_invite`), and unread inbox updates (`GET /v1/inbox`, `POST /v1/inbox/{id}/read`).

## 3. Windows Tauri 2 Shell (`apps/desktop/`) Architecture

- Follows the repository constraint in `AGENTS.md`: embeds the exported Expo SPA assets (`apps/client/dist` via `apps/client/app.json` `"output": "single"`) inside Tauri 2 WebView2 rather than bundling Python/OR-Tools locally or requiring a background desktop daemon.
- `apps/desktop/scripts/prepare-dist.mjs` verifies required Web export artifacts (`index.html`, `localhands.svg`, `_expo/`), validates `tauri.conf.json` (`build.frontendDist === "../dist"`), and mirrors `apps/client/dist` into `apps/desktop/dist` cleanly.
- `apps/desktop/src-tauri/capabilities/default.json` grants least-privilege `core:default` window capabilities; `tauri.conf.json` configures explicit CSP headers for HTTPS API connectivity and `1280x860` default / `900x640` minimum dimensions.

## 4. Explicit Unexecuted Gates & Blockers

1. **Windows Installer Compilation**: `cargo` and `rustc` are not installed on this machine (`cargo: MISSING`, `rustc: MISSING`). Once Rust + MSVC Build Tools + Tauri CLI + `.ico` icon assets are present, run `pnpm build:web && node apps/desktop/scripts/prepare-dist.mjs` followed by `cargo tauri build` inside `apps/desktop`.
2. **Android & iOS Native Store / Preview Builds**: `adb` and `java` are absent locally, and iOS compilation requires macOS/Xcode or EAS cloud build credentials.
3. **External Partner Pilot & Hosted Email**: Real partner onboarding sessions, hosted SMTP confirmation/recovery, and production PostgreSQL load tests remain external operational steps rather than code-complete claims.
