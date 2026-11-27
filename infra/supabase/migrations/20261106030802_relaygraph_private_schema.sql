begin;
create schema relaygraph;
create role relaygraph_app nologin;
revoke all on schema relaygraph from public, anon, authenticated;

create table relaygraph.users (
    id varchar primary key,
    email varchar not null unique,
    name varchar not null,
    password text not null
);

create table relaygraph.auth_identities (
    issuer varchar not null,
    subject varchar not null,
    user_id varchar not null unique references relaygraph.users (id),
    primary key (issuer, subject)
);

create table relaygraph.projects (
    id varchar primary key,
    owner_id varchar not null references relaygraph.users (id),
    join_code varchar not null unique,
    revision integer not null,
    state json not null
);

create table relaygraph.sessions (
    token_hash varchar primary key,
    user_id varchar not null references relaygraph.users (id),
    expires integer not null
);

create table relaygraph.user_profiles (
    user_id varchar primary key references relaygraph.users (id),
    preferences json not null
);

create table relaygraph.contributions (
    id varchar primary key,
    source_key varchar not null unique,
    user_id varchar not null references relaygraph.users (id),
    project_id varchar not null references relaygraph.projects (id),
    recorded_by varchar not null references relaygraph.users (id),
    minutes integer not null,
    points integer not null,
    attendance integer not null,
    created_at varchar not null
);

create table relaygraph.inbox_messages (
    id varchar primary key,
    recipient_id varchar not null references relaygraph.users (id),
    sender_id varchar not null references relaygraph.users (id),
    project_id varchar not null references relaygraph.projects (id),
    subject varchar(160) not null,
    body text not null,
    created_at varchar not null,
    read_at varchar
);

create table relaygraph.memberships (
    project_id varchar not null references relaygraph.projects (id),
    user_id varchar not null references relaygraph.users (id),
    primary key (project_id, user_id)
);

create index ix_contributions_user_id on relaygraph.contributions (user_id);
create index ix_contributions_project_id on relaygraph.contributions (project_id);
create index ix_contributions_recorded_by on relaygraph.contributions (recorded_by);
create index ix_inbox_messages_recipient_id on relaygraph.inbox_messages (recipient_id);
create index ix_inbox_messages_sender_id on relaygraph.inbox_messages (sender_id);
create index ix_inbox_messages_project_id on relaygraph.inbox_messages (project_id);
create index ix_memberships_user_id on relaygraph.memberships (user_id);
create index ix_projects_owner_id on relaygraph.projects (owner_id);
create index ix_sessions_user_id on relaygraph.sessions (user_id);

revoke all on all tables in schema relaygraph from public, anon, authenticated;
grant usage on schema relaygraph to relaygraph_app;
grant select, insert on relaygraph.users, relaygraph.auth_identities,
    relaygraph.memberships, relaygraph.contributions to relaygraph_app;
grant select, insert, update on relaygraph.projects, relaygraph.user_profiles,
    relaygraph.inbox_messages to relaygraph_app;
grant select, insert, delete on relaygraph.sessions to relaygraph_app;

-- The backend role enforces application authorization in FastAPI.
-- RLS denies every other non-owner role even if a table grant is added later.
do $policies$
declare
    table_name text;
begin
    foreach table_name in array array[
        'users', 'auth_identities', 'projects', 'sessions', 'user_profiles',
        'contributions', 'inbox_messages', 'memberships'
    ]
    loop
        execute format('alter table relaygraph.%I enable row level security', table_name);
        execute format(
            'create policy backend_access on relaygraph.%I to relaygraph_app using (true) with check (true)',
            table_name
        );
    end loop;
end
$policies$;
commit;

;
