BEGIN;

CREATE TABLE relaygraph.saved_opportunities (
    user_id VARCHAR NOT NULL REFERENCES relaygraph.users(id) ON DELETE CASCADE,
    project_id VARCHAR NOT NULL REFERENCES relaygraph.projects(id) ON DELETE CASCADE,
    created_at VARCHAR NOT NULL,
    PRIMARY KEY (user_id, project_id)
);

CREATE INDEX ix_saved_opportunities_project_id ON relaygraph.saved_opportunities (project_id);
ALTER TABLE relaygraph.saved_opportunities ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON relaygraph.saved_opportunities FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, DELETE ON relaygraph.saved_opportunities TO relaygraph_app;
CREATE POLICY backend_access ON relaygraph.saved_opportunities TO relaygraph_app USING (true) WITH CHECK (true);

COMMIT;
