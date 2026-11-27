# Event staff access milestone

This milestone adds explicit, revocable access to one assigned community event. It does not grant organization-wide administration or change the existing project owner.

| Role | Can do | Cannot do |
| --- | --- | --- |
| Owner | Invite/revoke staff and use all existing host tools | Award themselves service credit |
| Coordinator | Review this event's ordinary role applications, attendance, claims, verified hours, audit and CSV; send scoped announcements | Manage staff, edit/publish the event, see private task plans or credential evidence, review specialist missions/deliveries, certify outcomes, award themselves or the owner time |
| Check-in helper | See names, roles and attendance for this event; mark attendance during the onsite window | See hour claims, correction notes, contribution records, other events, contact profiles; approve hours, send announcements or download the report |

## Workflow

1. The owner of a reviewed organization's dated public-venue event chooses an existing participant or an accepted, unblocked friend and sends a scoped invitation.
2. The recipient sees exactly which event and permissions are offered and explicitly accepts or declines. An invitation alone grants no access. Staff access creates neither project membership nor a volunteer commitment.
3. Accepted staff open a dedicated workspace from My community or Inbox. Coordinators reuse the real attendance/hour and announcement routes. Helpers receive a reduced server projection, not merely hidden controls.
4. Only the owner changes access. Revocation applies immediately to subsequent API calls. Invitations expire after seven days; accepted access remains until revoked so post-event hours can be reviewed.

## Permission and data boundaries

Store private `event_staff` invitation/history records in the existing revisioned project document and strip them from generic output. Keep owner-only authorization unchanged for task plans, matching, publication, equipment, credentials and outcome reviews. Extend only enumerated roster, ordinary role-confirmation and announcement actions. Every operation checks current event-scoped permissions on the server. Helper attendance is limited to one hour before the start through six hours after the end and never awards credit. The existing contribution ledger remains canonical, with the actual coordinator recorded as verifier.

## Verification

Test invited versus accepted access, recipient-only consent, helper redaction and denied exports/approval, coordinator-only event scope, specialist/self/owner credit denial, immediate revocation, stale writes, expired invitations and normal volunteer workflows. The demo uses only fictional people in an isolated database. Hosted migration/runtime, organization-wide roles and a real partner pilot remain separate release gates.

## Delivered and verified locally

The full suite passes 108 tests. Typechecking, web export and the sandbox checker pass. Four new permission tests cover recipient consent, no implicit membership/commitment, event-only access, ordinary role confirmation, canonical hour review/correction, no self/owner awards, helper response redaction, attendance window, denied exports/broadcasts, stale writes, expiry, specialist review denial and revocation before replay.

Browser checks covered both staff roles on phone and desktop, a 30-minute coordinator verification, participant announcements, reload persistence, denial through an old revoked link, and owner invitation/recipient acceptance/revocation. The 390-pixel layouts had no page overflow. Screenshots are under `docs/screenshots/event-staff-*.jpg`.

Try **SANDBOX DEMO → Open event staff invitations**. Accept the helper role in My community and mark Alex present. In the header controls, let Nora offer coordinator access; review and accept this fresh offer, confirm Maya’s place, enter actual minutes for Alex, and approve his time. Send an announcement, then let Nora end access. For the owner perspective, create a dated public-venue event as a reviewed fictional organization, invite a teammate in its Hosting panel, and use the header’s **Let a teammate accept a staff offer** control. These scripted turns operate only as fictional actors inside the isolated demo.
