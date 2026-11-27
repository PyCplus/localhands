BEGIN;

CREATE TABLE relaygraph.notification_email_verifications (
    user_id VARCHAR PRIMARY KEY REFERENCES relaygraph.users(id) ON DELETE CASCADE,
    email VARCHAR NOT NULL,
    code_hash VARCHAR(64),
    sent_at BIGINT NOT NULL,
    expires_at BIGINT NOT NULL,
    verified_at BIGINT
);

ALTER TABLE relaygraph.notification_email_verifications ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON relaygraph.notification_email_verifications FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE ON relaygraph.notification_email_verifications TO relaygraph_app;
CREATE POLICY backend_access ON relaygraph.notification_email_verifications TO relaygraph_app USING (true) WITH CHECK (true);

COMMIT;
