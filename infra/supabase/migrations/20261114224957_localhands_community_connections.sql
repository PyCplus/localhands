-- Community priorities, connections, reports and badge acknowledgments.

BEGIN;

CREATE TABLE relaygraph.community_priorities (
	id VARCHAR NOT NULL, 
	author_id VARCHAR NOT NULL, 
	title VARCHAR(100) NOT NULL, 
	description TEXT NOT NULL, 
	city VARCHAR(100) NOT NULL, 
	region VARCHAR(100) NOT NULL, 
	country VARCHAR(100) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	created_at VARCHAR NOT NULL, 
	revision INTEGER NOT NULL, 
	outcome TEXT NOT NULL, 
	source_project_id VARCHAR, 
	PRIMARY KEY (id), 
	FOREIGN KEY(author_id) REFERENCES relaygraph.users (id), 
	FOREIGN KEY(source_project_id) REFERENCES relaygraph.projects (id)
);

CREATE TABLE relaygraph.priority_support (
	priority_id VARCHAR NOT NULL, 
	user_id VARCHAR NOT NULL, 
	kinds JSON NOT NULL, 
	notify BOOLEAN NOT NULL, 
	PRIMARY KEY (priority_id, user_id), 
	FOREIGN KEY(priority_id) REFERENCES relaygraph.community_priorities (id), 
	FOREIGN KEY(user_id) REFERENCES relaygraph.users (id)
);

CREATE INDEX ix_priority_support_user_id ON relaygraph.priority_support (user_id);

CREATE TABLE relaygraph.priority_projects (
	project_id VARCHAR NOT NULL, 
	priority_id VARCHAR NOT NULL, 
	outcome TEXT NOT NULL, 
	PRIMARY KEY (project_id), 
	FOREIGN KEY(project_id) REFERENCES relaygraph.projects (id), 
	FOREIGN KEY(priority_id) REFERENCES relaygraph.community_priorities (id)
);

CREATE INDEX ix_priority_projects_priority_id ON relaygraph.priority_projects (priority_id);

CREATE TABLE relaygraph.friendships (
	low_id VARCHAR NOT NULL, 
	high_id VARCHAR NOT NULL, 
	requester_id VARCHAR NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	changed_at VARCHAR NOT NULL, 
	blocked_by JSON NOT NULL, 
	PRIMARY KEY (low_id, high_id), 
	FOREIGN KEY(low_id) REFERENCES relaygraph.users (id), 
	FOREIGN KEY(high_id) REFERENCES relaygraph.users (id), 
	FOREIGN KEY(requester_id) REFERENCES relaygraph.users (id)
);

CREATE INDEX ix_friendships_high_id ON relaygraph.friendships (high_id);

CREATE TABLE relaygraph.direct_messages (
	id VARCHAR NOT NULL, 
	sender_id VARCHAR NOT NULL, 
	recipient_id VARCHAR NOT NULL, 
	body TEXT NOT NULL, 
	created_at VARCHAR NOT NULL, 
	read_at VARCHAR, 
	PRIMARY KEY (id), 
	FOREIGN KEY(sender_id) REFERENCES relaygraph.users (id), 
	FOREIGN KEY(recipient_id) REFERENCES relaygraph.users (id)
);

CREATE INDEX ix_direct_messages_recipient_id ON relaygraph.direct_messages (recipient_id);

CREATE INDEX ix_direct_messages_sender_id ON relaygraph.direct_messages (sender_id);

CREATE TABLE relaygraph.social_notices (
	id VARCHAR NOT NULL, 
	recipient_id VARCHAR NOT NULL, 
	actor_id VARCHAR NOT NULL, 
	kind VARCHAR(24) NOT NULL, 
	project_id VARCHAR, 
	created_at VARCHAR NOT NULL, 
	read_at VARCHAR, 
	PRIMARY KEY (id), 
	FOREIGN KEY(recipient_id) REFERENCES relaygraph.users (id), 
	FOREIGN KEY(actor_id) REFERENCES relaygraph.users (id), 
	FOREIGN KEY(project_id) REFERENCES relaygraph.projects (id)
);

CREATE INDEX ix_social_notices_recipient_id ON relaygraph.social_notices (recipient_id);

CREATE TABLE relaygraph.member_reports (
	id VARCHAR NOT NULL, 
	reporter_id VARCHAR NOT NULL, 
	kind VARCHAR(16) NOT NULL, 
	target_id VARCHAR NOT NULL, 
	reason TEXT NOT NULL, 
	created_at VARCHAR NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(reporter_id) REFERENCES relaygraph.users (id)
);

CREATE INDEX ix_member_reports_reporter_id ON relaygraph.member_reports (reporter_id);

CREATE TABLE relaygraph.badge_awards (
	user_id VARCHAR NOT NULL, 
	badge_id VARCHAR(40) NOT NULL, 
	project_id VARCHAR NOT NULL, 
	earned_at VARCHAR NOT NULL, 
	seen_at VARCHAR, 
	PRIMARY KEY (user_id, badge_id), 
	FOREIGN KEY(user_id) REFERENCES relaygraph.users (id), 
	FOREIGN KEY(project_id) REFERENCES relaygraph.projects (id)
);

DO $$
DECLARE table_name text;
BEGIN
    FOREACH table_name IN ARRAY ARRAY['community_priorities', 'priority_support', 'priority_projects', 'friendships', 'direct_messages', 'social_notices', 'member_reports', 'badge_awards']
    LOOP
        EXECUTE format('ALTER TABLE relaygraph.%I ENABLE ROW LEVEL SECURITY', table_name);
        EXECUTE format('REVOKE ALL ON relaygraph.%I FROM PUBLIC, anon, authenticated', table_name);
        EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON relaygraph.%I TO relaygraph_app', table_name);
        EXECUTE format('CREATE POLICY backend_access ON relaygraph.%I TO relaygraph_app USING (true) WITH CHECK (true)', table_name);
    END LOOP;
END
$$;

COMMIT;
