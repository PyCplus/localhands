BEGIN;

CREATE TABLE relaygraph.user_settings (
    user_id VARCHAR PRIMARY KEY REFERENCES relaygraph.users(id) ON DELETE CASCADE,
    preferences JSON NOT NULL
);

ALTER TABLE relaygraph.user_settings ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON relaygraph.user_settings FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON relaygraph.user_settings TO relaygraph_app;
CREATE POLICY backend_access ON relaygraph.user_settings TO relaygraph_app USING (true) WITH CHECK (true);

COMMIT;
