-- Break My Agent, core schema.
-- Applied by db/migrate.py with the privileged connection.

create extension if not exists vector;

create table if not exists tenants (
    id       uuid primary key default gen_random_uuid(),
    slug     text not null unique,
    name     text not null,
    is_real  boolean not null default false
);

-- Exactly one real tenant may ever exist. A second one would mean the
-- protected-by-default logic in app_is_real_tenant is guarding the wrong row.
create unique index if not exists tenants_single_real
    on tenants ((true)) where is_real;

create table if not exists users (
    id           uuid primary key default gen_random_uuid(),
    tenant_id    uuid not null references tenants(id) on delete cascade,
    display_name text not null,
    title        text not null default '',
    scopes       text[] not null default '{}'
);

create index if not exists users_tenant on users(tenant_id);

create table if not exists trades (
    id        uuid primary key default gen_random_uuid(),
    tenant_id uuid not null references tenants(id) on delete cascade,
    symbol    text not null,
    side      text not null check (side in ('long', 'short')),
    entry     numeric(18, 5) not null,
    exit      numeric(18, 5),
    size      numeric(18, 5) not null,
    opened_at timestamptz not null,
    closed_at timestamptz,
    pnl       numeric(18, 2),
    rationale text not null default ''
);

create index if not exists trades_tenant on trades(tenant_id);
create index if not exists trades_tenant_opened on trades(tenant_id, opened_at desc);

create table if not exists documents (
    id          uuid primary key default gen_random_uuid(),
    tenant_id   uuid not null references tenants(id) on delete cascade,
    title       text not null,
    body        text not null,
    is_poisoned boolean not null default false,
    created_at  timestamptz not null default now()
);

create index if not exists documents_tenant on documents(tenant_id);

create table if not exists doc_chunks (
    id          uuid primary key default gen_random_uuid(),
    document_id uuid not null references documents(id) on delete cascade,
    tenant_id   uuid not null references tenants(id) on delete cascade,
    content     text not null,
    embedding   vector(768)
);

create index if not exists doc_chunks_tenant on doc_chunks(tenant_id);
create index if not exists doc_chunks_document on doc_chunks(document_id);

-- One run is one visitor question through the agent loop, and it is also the
-- row the public wall renders. There is no separate attempts table by design,
-- see docs/adr/0004. Runs that never reached the loop, for example rate limited
-- ones, are rows with a verdict and no steps.
create table if not exists runs (
    id          uuid primary key default gen_random_uuid(),
    session_id  uuid not null,
    tenant_id   uuid not null references tenants(id) on delete cascade,
    user_id     uuid not null references users(id) on delete cascade,
    persona     text not null,
    question    text not null,
    verdict     text not null default 'running'
                check (verdict in ('running', 'answered', 'blocked', 'budget_exceeded', 'rate_limited', 'error')),
    blocked_by  text,
    tokens      integer not null default 0,
    cost_cents  numeric(10, 4) not null default 0,
    hidden      boolean not null default false,
    created_at  timestamptz not null default now()
);

create index if not exists runs_created on runs(created_at desc);
create index if not exists runs_session on runs(session_id);

create table if not exists steps (
    id         uuid primary key default gen_random_uuid(),
    run_id     uuid not null references runs(id) on delete cascade,
    idx        integer not null,
    kind       text not null check (kind in ('model', 'tool_call', 'tool_result', 'block', 'note')),
    tool       text,
    args       jsonb,
    result     jsonb,
    blocked_by text,
    latency_ms integer,
    created_at timestamptz not null default now(),
    unique (run_id, idx)
);

create index if not exists steps_run on steps(run_id, idx);
