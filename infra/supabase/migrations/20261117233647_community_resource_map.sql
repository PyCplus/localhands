BEGIN;

CREATE EXTENSION IF NOT EXISTS postgis WITH SCHEMA extensions;

CREATE TABLE relaygraph.resource_organizations (
    owner_id varchar PRIMARY KEY REFERENCES relaygraph.users(id) ON DELETE CASCADE,
    name varchar(100) NOT NULL,
    kind varchar(32) NOT NULL,
    website varchar(300) NOT NULL,
    verified_at varchar
);

CREATE TABLE relaygraph.resource_publications (
    project_id varchar PRIMARY KEY REFERENCES relaygraph.projects(id) ON DELETE CASCADE,
    organization_id varchar NOT NULL REFERENCES relaygraph.resource_organizations(owner_id) ON DELETE CASCADE,
    latitude double precision NOT NULL,
    longitude double precision NOT NULL,
    confirmed_at varchar NOT NULL,
    expires_at varchar NOT NULL,
    priority varchar(10) NOT NULL,
    logistics varchar(500) NOT NULL,
    CONSTRAINT resource_coordinates CHECK (latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180),
    CONSTRAINT resource_priority CHECK (priority IN ('low', 'normal', 'high'))
);

CREATE INDEX ix_resource_publications_organization_id ON relaygraph.resource_publications (organization_id);
CREATE INDEX resource_map_bounds_gix ON relaygraph.resource_publications USING gist (
    extensions.st_setsrid(extensions.st_makepoint(longitude, latitude), 4326)
);

GRANT USAGE ON SCHEMA extensions TO relaygraph_app;
ALTER TABLE relaygraph.resource_organizations ENABLE ROW LEVEL SECURITY;
ALTER TABLE relaygraph.resource_publications ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON relaygraph.resource_organizations, relaygraph.resource_publications FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT ON relaygraph.resource_organizations TO relaygraph_app;
GRANT UPDATE (name, kind, website, verified_at) ON relaygraph.resource_organizations TO relaygraph_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON relaygraph.resource_publications TO relaygraph_app;
CREATE POLICY backend_access ON relaygraph.resource_organizations TO relaygraph_app USING (true) WITH CHECK (true);
CREATE POLICY backend_access ON relaygraph.resource_publications TO relaygraph_app USING (true) WITH CHECK (true);

COMMIT;
