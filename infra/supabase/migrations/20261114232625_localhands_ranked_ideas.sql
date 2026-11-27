-- Three ranked local ideas per neighbor, including notes and priority links.

BEGIN;

CREATE TABLE relaygraph.poll_ideas (
	id VARCHAR(64) NOT NULL, 
	area VARCHAR(200) NOT NULL, 
	city VARCHAR(100) NOT NULL, 
	region VARCHAR(100) NOT NULL, 
	country VARCHAR(100) NOT NULL, 
	title VARCHAR(100) NOT NULL, 
	priority_id VARCHAR, 
	PRIMARY KEY (id), 
	UNIQUE (priority_id), 
	FOREIGN KEY(priority_id) REFERENCES relaygraph.community_priorities (id)
);

CREATE INDEX ix_poll_ideas_area ON relaygraph.poll_ideas (area);

CREATE TABLE relaygraph.poll_answers (
	user_id VARCHAR NOT NULL, 
	area VARCHAR(200) NOT NULL, 
	rank INTEGER NOT NULL, 
	idea_id VARCHAR(64) NOT NULL, 
	note TEXT NOT NULL, 
	PRIMARY KEY (user_id, area, rank), 
	CONSTRAINT poll_rank_range CHECK (rank BETWEEN 1 AND 3), 
	CONSTRAINT poll_answer_unique_idea UNIQUE (user_id, area, idea_id), 
	FOREIGN KEY(user_id) REFERENCES relaygraph.users (id), 
	FOREIGN KEY(idea_id) REFERENCES relaygraph.poll_ideas (id)
);

CREATE INDEX ix_poll_answers_area ON relaygraph.poll_answers (area);

CREATE INDEX ix_poll_answers_idea_id ON relaygraph.poll_answers (idea_id);

DO $$
DECLARE table_name text;
BEGIN
    FOREACH table_name IN ARRAY ARRAY['poll_ideas', 'poll_answers']
    LOOP
        EXECUTE format('ALTER TABLE relaygraph.%I ENABLE ROW LEVEL SECURITY', table_name);
        EXECUTE format('REVOKE ALL ON relaygraph.%I FROM PUBLIC, anon, authenticated', table_name);
        EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON relaygraph.%I TO relaygraph_app', table_name);
        EXECUTE format('CREATE POLICY backend_access ON relaygraph.%I TO relaygraph_app USING (true) WITH CHECK (true)', table_name);
    END LOOP;
END
$$;

COMMIT;
