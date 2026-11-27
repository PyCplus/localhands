# LocalHands notification email

Settings gives accounts with a verified address separate email opt-ins for upcoming events and direct messages. Both settings default to off. In-app reminders and message badges are independent. Notification email has its own configuration and worker process. Verifying an address here enables notification preferences and does not change how the member signs in or resets their password.

## Enable delivery

1. Apply the private database migrations before deploying the API. The email queue migration is `20261115063218_localhands_notification_outbox.sql`.
2. Set `NOTIFICATION_EMAIL_ENABLED=1`, `NOTIFICATION_APP_URL` to the public HTTPS application URL, and the `NOTIFICATION_SMTP_*` variables shown in `.env.example`. Use credentials for an authenticated SMTP sender verified by your email provider. Keep secrets on the API and worker. Both services need the same database configuration and notification settings.
3. For local password accounts, open **Settings**, request an email verification code, and enter the code from the mailbox tied to that account. Managed accounts already verified by the authentication provider can skip this step. Sandbox visitors have no email delivery access.
4. Run `pnpm notifications:run` beside the API. With the Docker image, use the same image and replace the command with `sh -c 'PYTHONPATH=services/api services/api/.venv/bin/python -m app.notification_worker'`. Run a single batch with `pnpm notifications:run --once`.
5. Test with verified accounts you control. Opt the recipient into both email types, send an unread direct message between accepted friends, and confirm the recipient or have them host a dated event starting within 24 hours. Check delivery in the test inbox and verify that disabling the switches prevents later sends.

## Delivery behavior

- Direct-message alerts are queued with the message write. A worker checks active friendship, unread state, and opt-in before sending. The email contains no message text or sender name.
- Event reminders are discovered even if the host and volunteers have closed the app. They apply to the organizer and confirmed participants in the 24 hours before an event starts. Before delivery the worker rechecks attendance, event schedule, and opt-in. A changed start time replaces the pending reminder for the old time. Email includes the start time and a link to LocalHands.
- The queue stores source identifiers and delivery state. Leases let a worker recover after an interrupted batch. Temporary failures retry with a one-minute, five-minute, 30-minute, and one-hour schedule up to the job’s expiry. Terminal queue records expire after 30 days. SMTP acceptance and the final database write are separate operations. A process interruption between them can deliver a duplicate with the same Message-ID.
- The API sends verification codes directly so the queue never needs to store a plaintext code. The database holds only the code’s digest and ties it to the existing account and email address. A code expires after 15 minutes and can be used once. Requesting another code replaces the old one.
- The sandbox leaves the email switches disabled and has no delivery access. Automated tests exercise the worker through an in-memory mail sender. A separate local smoke test used an authenticated TLS SMTP listener to receive a verification code, an event reminder, and a direct-message alert with no duplicate email on the second worker run. Production delivery needs a configured relay and delivery verification.
