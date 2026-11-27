BEGIN;

CREATE TABLE relaygraph.organization_skill_evidence (
    id varchar PRIMARY KEY,
    organization_id varchar NOT NULL REFERENCES relaygraph.resource_organizations(owner_id) ON DELETE CASCADE,
    user_id varchar NOT NULL REFERENCES relaygraph.users(id) ON DELETE CASCADE,
    skill varchar(40) NOT NULL,
    organization_verified_at varchar NOT NULL,
    reviewed_at varchar NOT NULL,
    valid_until varchar NOT NULL,
    revoked_at varchar,
    revoked_by varchar
);

CREATE INDEX ix_organization_skill_evidence_organization_id ON relaygraph.organization_skill_evidence (organization_id);
CREATE INDEX ix_organization_skill_evidence_user_id ON relaygraph.organization_skill_evidence (user_id);
CREATE UNIQUE INDEX uq_organization_skill_evidence_active ON relaygraph.organization_skill_evidence (organization_id, user_id, skill)
    WHERE revoked_at IS NULL;

ALTER TABLE relaygraph.organization_skill_evidence ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON relaygraph.organization_skill_evidence FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT ON relaygraph.organization_skill_evidence TO relaygraph_app;
GRANT UPDATE (revoked_at, revoked_by) ON relaygraph.organization_skill_evidence TO relaygraph_app;
CREATE POLICY backend_access ON relaygraph.organization_skill_evidence TO relaygraph_app USING (true) WITH CHECK (true);

COMMIT;
