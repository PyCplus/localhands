BEGIN;

CREATE TABLE relaygraph.notification_emails (
    id VARCHAR(64) PRIMARY KEY,
    recipient_id VARCHAR NOT NULL REFERENCES relaygraph.users(id) ON DELETE CASCADE,
    kind VARCHAR(20) NOT NULL,
    source_id VARCHAR NOT NULL,
    state VARCHAR(12) NOT NULL,
    attempts INTEGER NOT NULL,
    next_attempt_at BIGINT NOT NULL,
    expires_at BIGINT NOT NULL,
    claim_token VARCHAR(32)
);

CREATE INDEX ix_notification_emails_due ON relaygraph.notification_emails (state, next_attempt_at);
CREATE INDEX ix_notification_emails_recipient_id ON relaygraph.notification_emails (recipient_id);

ALTER TABLE relaygraph.notification_emails ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON relaygraph.notification_emails FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON relaygraph.notification_emails TO relaygraph_app;
CREATE POLICY backend_access ON relaygraph.notification_emails TO relaygraph_app USING (true) WITH CHECK (true);

COMMIT;
