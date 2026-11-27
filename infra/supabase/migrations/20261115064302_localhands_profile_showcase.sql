BEGIN;

CREATE TABLE relaygraph.member_showcases (
    user_id VARCHAR PRIMARY KEY REFERENCES relaygraph.users(id) ON DELETE CASCADE,
    about VARCHAR(280) NOT NULL,
    featured_badge_ids JSON NOT NULL
);

ALTER TABLE relaygraph.member_showcases ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON relaygraph.member_showcases FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE ON relaygraph.member_showcases TO relaygraph_app;
CREATE POLICY backend_access ON relaygraph.member_showcases TO relaygraph_app USING (true) WITH CHECK (true);

COMMIT;
