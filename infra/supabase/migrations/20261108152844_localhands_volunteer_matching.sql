-- LocalHands opted-in recruitment. Existing identities stay in the private schema.

begin;

CREATE TABLE relaygraph.volunteer_search (
	user_id VARCHAR NOT NULL, 
	available BOOLEAN NOT NULL, 
	capacity INTEGER NOT NULL, 
	city VARCHAR(100) NOT NULL, 
	region VARCHAR(100) NOT NULL, 
	country VARCHAR(100) NOT NULL, 
	lat FLOAT, 
	lng FLOAT, 
	radius_km INTEGER NOT NULL, 
	PRIMARY KEY (user_id), 
	FOREIGN KEY(user_id) REFERENCES relaygraph.users (id)
);

CREATE INDEX ix_volunteer_search_city ON relaygraph.volunteer_search (city);

CREATE INDEX ix_volunteer_search_lat ON relaygraph.volunteer_search (lat);

alter table relaygraph.volunteer_search enable row level security;

revoke all on relaygraph.volunteer_search from public, anon, authenticated;

grant select, insert, update, delete on relaygraph.volunteer_search to relaygraph_app;

create policy backend_access on relaygraph.volunteer_search to relaygraph_app using (true) with check (true);

CREATE TABLE relaygraph.volunteer_search_skills (
	skill VARCHAR(40) NOT NULL, 
	user_id VARCHAR NOT NULL, 
	PRIMARY KEY (skill, user_id), 
	FOREIGN KEY(user_id) REFERENCES relaygraph.volunteer_search (user_id)
);

CREATE INDEX ix_volunteer_search_skills_user_id ON relaygraph.volunteer_search_skills (user_id);

alter table relaygraph.volunteer_search_skills enable row level security;

revoke all on relaygraph.volunteer_search_skills from public, anon, authenticated;

grant select, insert, update, delete on relaygraph.volunteer_search_skills to relaygraph_app;

create policy backend_access on relaygraph.volunteer_search_skills to relaygraph_app using (true) with check (true);

CREATE TABLE relaygraph.role_invitations (
	id VARCHAR NOT NULL, 
	project_id VARCHAR NOT NULL, 
	user_id VARCHAR NOT NULL, 
	role_id VARCHAR(100) NOT NULL, 
	role_signature VARCHAR(64) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	created_at VARCHAR NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(project_id) REFERENCES relaygraph.projects (id), 
	FOREIGN KEY(user_id) REFERENCES relaygraph.users (id)
);

CREATE INDEX ix_role_invitations_project_id ON relaygraph.role_invitations (project_id);

CREATE INDEX ix_role_invitations_status ON relaygraph.role_invitations (status);

CREATE INDEX ix_role_invitations_user_id ON relaygraph.role_invitations (user_id);

CREATE UNIQUE INDEX uq_role_invitation_pending ON relaygraph.role_invitations (project_id, user_id) WHERE status = 'invited';

alter table relaygraph.role_invitations enable row level security;

revoke all on relaygraph.role_invitations from public, anon, authenticated;

grant select, insert, update, delete on relaygraph.role_invitations to relaygraph_app;

create policy backend_access on relaygraph.role_invitations to relaygraph_app using (true) with check (true);

commit;

;
