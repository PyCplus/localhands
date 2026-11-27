# Competitive product expansion delivery

Historical reference. For current priorities and acceptance criteria, use the [LocalHands product roadmap](LOCALHANDS_PRODUCT_ROADMAP.md).

The user authorized implementation of [the supplied strategy](COMPETITIVE_PRODUCT_STRATEGY.md) on November 18, 2026. Its priority order supersedes adding the remaining niches for their own sake. The 270 candidates are a screened backlog, not 270 promised features. Partner outreach, legal decisions, payments, store publication, and interviews require their respective real-world inputs.

## Initial repository audit, before the competitive product release

| Capability | Finding | Existing implementation / verification path |
| --- | --- | --- |
| Verified minutes and points | Working locally | `recognition.py`, `community.py`, `test_community.py`, `test_recognition.py`. Host confirms attendance, reload impact. |
| Event membership, role consent and cancellation | Working locally | `community.py`, `recruitment.py`, `test_recruitment.py`. Request, confirm, withdraw, review recovery. |
| Reminders and targeted communications | Working locally; live deployment needs verification | `event_reminders.py`, `notifications.py`, notification tests. Confirmed participant receives scoped reminder. |
| Own hours table, CSV and print | Not built | Current My impact offers only a short contribution history. |
| Filterable roster, manual attendance trail, bulk decisions | Partial | Host panel handles one signup at a time; no distinct attendance evidence. |
| Corrections and pending hour claims | Not built | Unique contribution key prevents duplicates; no correction audit. |
| My Schedule and calendar downloads | Not built | Project/event dates already have UTC instants and an IANA zone. |
| Standard event reporting and export | Not built | Canonical signups, contribution ledger and accepted inventory exist. |
| Mission Control | Not built | DAG, kits, inventory, transport, loans and recruitment exist separately. |
| Organization staff roles, crews, recurring shifts and waitlists | Not built | Current authorization is project-owner based. Do not grant implied coordinator permissions. |
| Public production release | Unverified | Preserve local/live separation; local tests are not a production release. |

## Implementation sequence

1. Add a private Service Passport projection of the existing contribution ledger, safe CSV and print. Preserve stable receipt IDs and show verifier, activity date and role.
2. Add project-scoped, audited attendance and actual-minute confirmation/correction. Bulk decisions use one revision-checked transaction and never award no-shows. Exports contain only authorized roster data.
3. Add pending participant hour claims to existing projects. Host approval feeds the same attendance contribution key. Claims never independently increase totals. Separate approval from arrival evidence.
4. Add My Schedule from canonical requests/confirmations and owner events, with privacy-safe UTC ICS and explicit cancellation links to the existing flow.
5. Add event report cards and export using distinct registration, attendance, verified-time and actual-receipt metrics.
6. Add recomputable Mission Control requirements and actions. Read accepted commitments, received goods, kit builds, transport handoffs, loans and DAG progress directly. Pending invitations never count as committed people; pledges never count as delivered goods. Keep critical execution blockers separate from coverage.
7. Test authorization, retries, corrections, stale revisions, CSV injection, calendar escaping/timezones, sandbox isolation and readiness semantics. Export and inspect the responsive web UI.

## Persistence and permission boundaries

Extend the existing versioned project document with private `service_tracking` containing attendance events, claims and time-review history. This is evidence and workflow state; `contributions` remains the only verified-time ledger. Every write uses the existing optimistic revision transaction. Serialize concurrent time writes per volunteer before checking duplicate dates. No hosted schema migration is required for these document extensions. Strip the private document from general project responses and expose only owner/self projections through the new endpoints.

Project owners and explicitly accepted event coordinators can confirm/correct actual hours or export that event’s roster. Coordinators cannot award themselves or the owner credit. Check-in helpers receive only reduced attendance access. A volunteer can read only their own transcript, claims and schedule. Off-platform organization claims, organization-wide staff administration, QR attendance, expiring public transcripts and formal school acceptance remain separate deliverables. Do not claim production or school approval from local demonstration evidence.

## Release and follow-up gates

Service Passport, the roster, schedules, Crew Mode, outcome reviews, event staff access, same-organization preparation links, material alternatives and atomic contribution shopping lists now have local implementations. Next close deployment/authentication/worker verification, run the fresh two-account hosted journey, and prepare one safe partner pilot. Recurrence/waitlists, organization-wide administration, cross-organization requirement links, credential safeguards and public transcript links need their own security designs and acceptance tests. The strategy's higher-risk and CUT candidates remain deferred. Progress and actual test evidence are recorded in the implementation status and feature tracker.

## Delivered local interfaces

| Interface | Purpose |
| --- | --- |
| `GET /v1/me/service` | Own canonical records, own pending claims, eligible confirmed roles |
| `GET /v1/me/service.csv` | Private, formula-safe full transcript |
| `GET /v1/projects/{id}/service` | Capability-scoped roster; helpers receive names/roles/attendance, coordinators receive hours/claims/audit |
| `POST /v1/projects/{id}/service` | Revisioned/idempotent attendance, verification, correction, claim and dispute actions |
| `GET /v1/projects/{id}/service.csv` | Owner/coordinator event report without private audit notes or contact data |
| `GET /v1/me/schedule` | Own hosting, pending/confirmed participation, accepted tasks and trips |
| `GET /v1/me/schedule/{id}.ics` | Confirmed/host calendar export using UTC instants and a stable UID |
| `GET /v1/projects/{id}/mission-control` | Authorized source-derived requirements and actionable gaps |
| `GET/POST /v1/projects/{id}/outcome` | Safe latest outcome, private owner history and revisioned evidence reviews |
| `GET/POST /v1/projects/{id}/crews` | Private event crew planning, individual friend consent and event-only windows |
| `GET/POST /v1/projects/{id}/staff` | Owner invitation/revocation, recipient-only consent and caller-bound retries |
| `GET/POST /v1/projects/{id}/preparation` | Owner-managed source references, explicit sharing, protected assembly gates and retained change reasons |
| `GET /v1/projects/{id}/kit-scenario` | Public/member read-only limiting-component and smaller-target alternatives |
| `POST /v1/projects/{id}/kit-scenarios` | Read-only combined-component preview; does not create offers |
| `GET /v1/projects/{id}/contribution-plan?target=...` | Exact shopping list, offer availability and current policies for a chosen total kit target |
| `POST /v1/projects/{id}/community` with `action: pledge_bundle` | Atomic reviewed ordinary item offers, expected revision and caller-bound idempotency |
| `GET /v1/me/event-staff` | Own event staff offers and accepted roles |
| `GET /v1/projects/{id}/staff-workspace` | Minimal role-scoped entry into one assigned event |
| `GET /v1/me/crew-invitations` | Recipient-only, live friendship-filtered crew invitations |

Calendar escaping, UTF-8 octet folding and UTC event fields follow the [RFC 5545 calendar specification](https://www.rfc-editor.org/rfc/rfc5545). The files deliberately exclude private inbox instructions. A record correction changes duration rather than silently moving the original service date. Date-only claims have a per-day total limit; they do not establish that exact clock intervals across projects were non-overlapping. CSV exports include all authorized records; the transcript print view follows the active filters. Browser print-to-PDF layout remains subject to the user's browser settings.
