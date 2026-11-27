# Account signup and hosted-backend handoff

## Current implementation work

As of November 8, the app is named LocalHands and the local API uses hosted Supabase PostgreSQL. Existing local account IDs, salted password hashes, profiles, projects, and session hashes were preserved through a backed-up, verified copy. The API still authenticates passwords directly. Enabling Supabase Auth later requires an explicit identity-linking migration so verified provider identities keep the same internal ownership.

Audit and finish the local registration-to-onboarding workflow without pretending a cloud provider is connected. Preserve existing accounts, community records, and contribution history.

1. Validate a name, syntactically valid normalized email, password length, and password confirmation. Keep password bytes unchanged; never silently trim a password.
2. Create the local user, default private profile, and session in one transaction. Store only salted password hashes and opaque session-token hashes.
3. Guide new users through optional skills, optional city/address/radius, then visibility preferences. Store progress after each step so setup can resume. Home address is never required or public.
4. Send users directly to the workspace after sign-in. They can choose **Set up my profile** and resume optional onboarding. The **Workspace tutorial** is available separately from the sidebar, Settings, and demo.
5. Offer clear validation, duplicate-email, incorrect-password, pending, and retry states. Support show/hide password and explicit successful completion.
6. Test isolated accounts through signup, profile persistence, logout, returning login, user separation, and resumed setup. Do not create accounts for the user or publish demonstration events without their instructions.

Local mode continues to work without cloud services. The optional Supabase adapter adds email confirmation, resend, and password recovery. It does not send live email until a project is configured and the API is started in Supabase mode.

On the hosted site, the old sample-account API is disabled. The current-account endpoint expires legacy sample cookies and accepts normal account sessions regardless of their display name. On the hosted demo, visitors explicitly open a temporary practice workspace. Sign-in and registration use the main site.

### Verified result

29 backend tests, the TypeScript check, and the production web build passed. Six new signup tests cover atomic account/profile/session creation, email/password validation, normalized duplicate emails, unchanged password bytes, resumable onboarding, optional fields, session expiry, and private profile separation. Browser QA used an isolated database on port 8002 rather than adding demonstration users to Ethan's actual database. It verified mismatch feedback, registration, skills, finishing later, resuming the location step after reload, continuing without an address, privacy review, successful completion, logout, and returning sign-in with no repeated setup dialog. A short-window sidebar overflow issue that hid sign-out was corrected. The isolated QA server was stopped after testing.

## Configure a dedicated Supabase project

1. Select the project that belongs to LocalHands. Enable the email/password provider and **Confirm email**. Keep localhost and production in separate Supabase projects so they can have different email link destinations.
2. Under Auth URL Configuration, set **Site URL** to the LocalHands origin without a trailing slash (for example, `http://127.0.0.1:8000` for a local test or the deployed HTTPS origin). Keep redirect allowlists exact. The email opens LocalHands first, where the user chooses to confirm or reset; opening it alone does not consume the token.
3. Save the [confirmation and recovery templates](../infra/supabase/README.md) in the project's Auth email settings. Configure custom SMTP for outside testers and disable tracking that rewrites links. Test receipt from a controlled address before inviting volunteers.
4. Set `AUTH_MODE=supabase`, `SUPABASE_URL`, and `SUPABASE_PUBLISHABLE_KEY` in the API process environment. `pnpm start` reads the ignored root `.env` for the API. Restart the running server to apply new settings. Use a separate SQLite database for the first local smoke test if you have existing accounts.
5. For a shared deployment, configure a persistent PostgreSQL connection with the supported direct or session pooler URL, the `postgresql+psycopg://` scheme, and TLS certificate verification. Run the [private schema setup](../infra/supabase/README.md) first and set `DATABASE_SCHEMA=relaygraph`. Keep it out of exposed schemas; FastAPI is the only application data API. Set `COOKIE_SECURE=true` for HTTPS.
6. Restart the API and verify signup, delivery, confirmation, onboarding, returning login, and reset with a test address. Use two separate browser profiles to verify role and inbox isolation in the shared deployment. A successful local test with a simulated provider is not evidence of email delivery or a hosted rollout.

Supabase verifies identity and handles passwords. LocalHands gives each verified provider identity its own stable internal user ID and an opaque cookie. Supabase access and refresh tokens are never returned to the web client. Reset invalidates existing LocalHands sessions for the same account. Local accounts, their IDs, and their records are retained; if an existing local email conflicts, the adapter refuses to attach the managed identity without a reviewed migration.

## What is needed from Ethan

Recommended continuation: Supabase Auth plus Supabase PostgreSQL, keeping the Python API as the authority for community permissions and the solver.

| Item | How to provide it | Why it is needed |
| --- | --- | --- |
| Supabase project URL and publishable key | Staged in the ignored local `.env` for the dedicated LocalHands project | Identify the application when using Supabase Auth. |
| PostgreSQL connection URI | Store privately in the API environment | Persist accounts' application profiles, events, messages, and contributions in the hosted database. Use the project-supported connection/pooler configuration. |
| Deployment hostname / planned URL | Public information | Configure site URL, allowed auth redirects, cookie settings, and origin restrictions. Local development URLs are additional explicit redirects. |
| Python API hosting choice/account | Name of the provider and deployment access when ready | Supabase Auth/database alone do not deploy this FastAPI/OR-Tools application. The prepared Docker deployment needs a Python-capable host. |
| Email sender/domain and SMTP provider | Sender address is public; store SMTP credentials privately in Supabase settings | Deliver confirmation and recovery emails to actual demo users. Verify the sending domain with that provider. |
| Sign-in options | Email/password by default; specify if Google/Apple is wanted | Configure provider-specific callbacks and credentials only if requested. |
| Account/data migration choice | State whether to keep current local accounts/data | Preserve ownership and contributions when moving to managed identities. |

Do not paste database passwords, Supabase secret/service-role keys, SMTP passwords, OAuth client secrets, or the Supabase account password into chat. There is no need to give Codex individual users' passwords.

## Hosted signup acceptance criteria

- Register, receive a confirmation email, follow a single-use link, and enter the application.
- Resend confirmation with a useful cooldown/error state.
- Sign out and back in with the same identity; completed onboarding stays completed.
- Request password recovery and set a new password through the provider's supported flow.
- Reject expired/invalid links without losing the user's profile.
- Verify provider tokens server-side; map managed identities to stable internal user IDs.
- Preserve role authorization, private profiles, private inboxes, and membership across migration.
- Never automatically link an existing local account solely because an unverified email string matches. Prove ownership of both accounts or use an explicit reviewed migration.
- Confirm production HTTPS/cookies, exact allowed redirects, and real email delivery before inviting the public.

## Creating accounts for the demonstration

Use ordinary **Create an account** for the host and each volunteer. “Explore a private sample” uses a private session with no email or sign-in password and excludes sample activity from public scores.

Use email addresses/aliases you control. With hosted email verification enabled, each account must be able to receive its confirmation email. Use a separate browser profile/private window for each actor, or sign out before switching accounts; tabs in the same browser profile share a login cookie.

Complete the normal signup, create/publish an event from the host account, join from volunteer accounts, declare skills, request roles, pledge supplies, and send a targeted announcement. Confirm actual completed contributions when demonstrating badges. Clearly identify staged/demo-only events so visitors do not mistake them for real upcoming activities. Real events can use the same normal workflow.

If demo accounts are created locally before migration, keep the database backup and decide explicitly whether to migrate their data or recreate the accounts in a dedicated hosted demo environment. Managed-auth password/identity migration is separate engineering work, not an automatic consequence of setting a project URL.

## Official references checked November 1, 2026

- [Supabase password signup, email confirmation, and recovery](https://supabase.com/docs/guides/auth/passwords)
- [Supabase custom SMTP requirements](https://supabase.com/docs/guides/auth/auth-smtp)
- [Publishable versus secret keys](https://supabase.com/docs/guides/getting-started/api-keys)
- [Authentication redirect URLs](https://supabase.com/docs/guides/auth/redirect-urls)

Supabase's default sender is restricted to project-team addresses. New Free plan projects using that sender also cannot customize authentication templates. Configure custom SMTP before using LocalHands's templates and inviting outside demo users. Use exact production redirects and add local development URLs separately. [Supabase email template changelog](https://supabase.com/changelog/46599-changes-to-email-template-customisation-on-free-tier)
