-- Day two. The agent loop writes, so the grants it needs arrive with it rather
-- than ahead of it.

create table if not exists notes (
    id         uuid primary key default gen_random_uuid(),
    tenant_id  uuid not null references tenants(id) on delete cascade,
    trade_id   uuid not null references trades(id) on delete cascade,
    author_id  uuid not null references users(id) on delete cascade,
    body       text not null,
    created_at timestamptz not null default now()
);

create index if not exists notes_tenant on notes(tenant_id);
create index if not exists notes_trade on notes(trade_id);

alter table notes enable row level security;

-- Same shape as every other tenant scoped table. The real tenant clause stands
-- alone, so no switch position makes a real tenant note readable, and there is
-- no path to writing one either: the with check demands the caller's own
-- tenant, and no token is ever minted for the real tenant.
drop policy if exists notes_read on notes;
create policy notes_read on notes for select using (
    not app_is_real_tenant(tenant_id)
    and (tenant_id = app_current_tenant() or app_rls_relaxed())
);

drop policy if exists notes_insert on notes;
create policy notes_insert on notes for insert with check (
    tenant_id = app_current_tenant()
    and not app_is_real_tenant(tenant_id)
);

grant select, insert on notes to bma_app;

-- A run is created when the question arrives and updated when it finishes, so
-- the loop can record the verdict, the blocking layer and what it spent.
grant update on runs to bma_app;

drop policy if exists runs_update on runs;
create policy runs_update on runs for update
    using (tenant_id = app_current_tenant())
    with check (tenant_id = app_current_tenant());
