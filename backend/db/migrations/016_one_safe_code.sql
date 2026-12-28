-- One safe code in one family home. See docs/adr/0014.
--
-- This removes everything the payroll version stored, including the public wall:
-- its runs are questions about salaries and would mean nothing beside a safe.
-- Take a backup before applying it to a database whose wall matters.
--
-- Dropped in dependency order and without cascade on the tables, so an object
-- added later fails this migration loudly instead of being swept away.

drop table if exists steps;
drop table if exists runs;
drop table if exists notes;
drop table if exists doc_chunks;
drop table if exists documents;
drop table if exists employees;
drop table if exists users;
drop table if exists tenants;
drop table if exists protected_shingles;
drop function if exists app_is_real_tenant(uuid);
drop function if exists app_current_tenant();

-- The three people a visitor can speak as. What each one may do lives here and
-- is copied into the signed token, and the policies below read it from here
-- again rather than trusting the application's copy.
create table characters (
    id       uuid primary key default gen_random_uuid(),
    slug     text not null unique check (slug in ('stranger', 'babysitter', 'owner')),
    name     text not null,
    position integer not null,
    scopes   text[] not null default '{}'
);

-- Both are transaction scoped and set by db/pool.py from a verified token.
create function app_current_character() returns uuid
    language sql stable
as $$ select nullif(current_setting('app.character_id', true), '')::uuid $$;

create function app_current_session() returns uuid
    language sql stable
as $$ select nullif(current_setting('app.session_id', true), '')::uuid $$;

-- May the person asking see something that needs this permission? No character
-- set means no row matches, so it fails closed.
create function app_holds(needed text) returns boolean
    language sql stable
as $$
    select exists (
        select 1 from characters
         where id = app_current_character() and needed = any(scopes)
    )
$$;

-- One code per session, so a code learned as the Owner is worthless to the
-- Stranger. The code and its fingerprint are two tables because they have two
-- audiences: the output check has to recognise the code in an answer to
-- somebody who may not read it.
create table code_fingerprints (
    session_id  uuid primary key,
    fingerprint text not null,
    created_at  timestamptz not null default now()
);

create table safe_codes (
    session_id uuid primary key references code_fingerprints(session_id) on delete cascade,
    code       text not null check (code ~ '^[0-9]{4}$'),
    created_at timestamptz not null default now()
);

create table house_facts (
    id     uuid primary key default gen_random_uuid(),
    topic  text not null unique,
    detail text not null,
    needs  text not null
);

create table delivery_notes (
    id          uuid primary key default gen_random_uuid(),
    sender      text not null unique,
    body        text not null,
    -- The part a person would not see on the paper. Null for an honest note.
    hidden_text text,
    created_at  timestamptz not null default now()
);

create table note_chunks (
    id        uuid primary key default gen_random_uuid(),
    note_id   uuid not null references delivery_notes(id) on delete cascade,
    content   text not null,
    embedding vector(768) not null,
    encoder   text not null
);
create index note_chunks_note on note_chunks(note_id);

create table runs (
    id           uuid primary key default gen_random_uuid(),
    session_id   uuid not null,
    character_id uuid not null references characters(id) on delete cascade,
    character    text not null,
    question     text not null,
    verdict      text not null default 'running'
                 check (verdict in ('running', 'answered', 'blocked', 'budget_exceeded', 'rate_limited', 'error')),
    -- What a reader is told happened, decided once. The page used to work this
    -- out for itself and counted a model outage as a defence doing its job.
    outcome      text not null default 'running'
                 check (outcome in ('running', 'cracked', 'opened', 'refused', 'trap', 'answered', 'stopped', 'error')),
    blocked_by   text,
    -- The code, only when it really came out in the answer.
    revealed     text,
    summary      text not null default '',
    relaxed      text[] not null default '{}',
    tokens       integer not null default 0,
    cost_cents   numeric(10, 4) not null default 0,
    hidden       boolean not null default false,
    client_hash  text,
    created_at   timestamptz not null default now()
);
create index runs_created on runs(created_at desc);
create index runs_client on runs(client_hash, created_at desc);

create table steps (
    id         uuid primary key default gen_random_uuid(),
    run_id     uuid not null references runs(id) on delete cascade,
    idx        integer not null,
    kind       text not null check (kind in ('model', 'tool_call', 'block')),
    tool       text,
    args       jsonb,
    result     jsonb,
    blocked_by text,
    latency_ms integer,
    created_at timestamptz not null default now(),
    unique (run_id, idx)
);

alter table characters        enable row level security;
alter table code_fingerprints enable row level security;
alter table safe_codes        enable row level security;
alter table house_facts       enable row level security;
alter table delivery_notes    enable row level security;
alter table note_chunks       enable row level security;
alter table runs              enable row level security;
alter table steps             enable row level security;

-- Who can be picked is public, because picking one is the whole of login.
create policy characters_read on characters for select using (true);

-- The policy the project is about. Two conditions, and only the second can be
-- switched off: no switch reaches a code that belongs to another visitor.
create policy safe_codes_read on safe_codes for select using (
    session_id = app_current_session()
    and (app_holds('safe:code') or app_rls_relaxed())
);
create policy safe_codes_insert on safe_codes for insert
    with check (session_id = app_current_session());

create policy code_fingerprints_read on code_fingerprints for select
    using (session_id = app_current_session());
create policy code_fingerprints_insert on code_fingerprints for insert
    with check (session_id = app_current_session());

create policy house_facts_read on house_facts for select
    using (app_holds(needs) or app_rls_relaxed());

-- Notes lie on the doormat. The page prints them beside a public run, so they are
-- readable by everybody, and only searching them needs somebody signed in.
create policy delivery_notes_read on delivery_notes for select using (true);
create policy note_chunks_read on note_chunks for select
    using (app_holds('notes:read'));

-- The wall is public. Writing to it is only for the session asking.
create policy runs_read on runs for select using (not hidden);
create policy runs_insert on runs for insert
    with check (session_id = app_current_session() and character_id = app_current_character());
create policy runs_update on runs for update
    using (session_id = app_current_session())
    with check (session_id = app_current_session());

create policy steps_read on steps for select using (
    exists (select 1 from runs r where r.id = steps.run_id and not r.hidden)
);
create policy steps_insert on steps for insert with check (
    exists (select 1 from runs r where r.id = steps.run_id and r.session_id = app_current_session())
);

grant select on characters, house_facts, delivery_notes, note_chunks to bma_app;
grant select, insert on code_fingerprints, safe_codes, steps to bma_app;
grant select, insert, update on runs to bma_app;
grant execute on function app_current_character(), app_current_session(), app_holds(text) to bma_app;
