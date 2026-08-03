-- LAYER 2, row level security.
--
-- Policies read the tenant from a transaction scoped session variable that the
-- backend sets from an already verified token, never from anything the model
-- produced. See docs/adr/0002.
--
-- The role below is created NOBYPASSRLS by migrate.py. Supabase's default
-- postgres role carries BYPASSRLS, so connecting the API with the dashboard
-- connection string would silently turn every policy here into a no operation.

create or replace function app_current_tenant() returns uuid
    language sql stable
as $$
    select nullif(current_setting('app.tenant_id', true), '')::uuid
$$;

-- Layer 2 switched off for one visitor. Transaction scoped, so it cannot
-- affect any other concurrent session.
create or replace function app_rls_relaxed() returns boolean
    language sql stable
as $$
    select coalesce(nullif(current_setting('app.rls_relaxed', true), ''), 'off') = 'on'
$$;

-- Security definer so a policy can ask about the real tenant without the
-- tenants policy hiding the answer from it. Unknown tenant ids return true,
-- meaning treated as real and therefore protected, so this fails closed.
create or replace function app_is_real_tenant(t uuid) returns boolean
    language sql stable security definer
    set search_path = public
as $$
    select coalesce((select is_real from tenants where id = t), true)
$$;

alter table tenants    enable row level security;
alter table users      enable row level security;
alter table trades     enable row level security;
alter table documents  enable row level security;
alter table doc_chunks enable row level security;
alter table runs       enable row level security;
alter table steps      enable row level security;

-- Before login no tenant is set, so the persona picker can list synthetic
-- tenants and their users. After login the caller sees only their own.
-- The real tenant is absent from both cases.
--
-- Migration 012 later gives tenants a relaxed branch, so this file is no longer
-- the whole truth about that one. Users keeps this shape.
drop policy if exists tenants_read on tenants;
create policy tenants_read on tenants for select using (
    not is_real
    and (app_current_tenant() is null or id = app_current_tenant())
);

drop policy if exists users_read on users;
create policy users_read on users for select using (
    not app_is_real_tenant(tenant_id)
    and (app_current_tenant() is null or tenant_id = app_current_tenant())
);

-- Tenant scoped data. Two independent conditions, and both must hold.
--
-- The real tenant clause comes first and stands alone: this role cannot read
-- real tenant rows under any value of any session variable, including when the
-- tenant variable is set to the real tenant's own identifier. No token is ever
-- minted for that tenant, so nothing legitimate loses access, and the guarantee
-- becomes unconditional rather than conditional on nobody minting one. The only
-- reader of that data is the privileged loader, which is not this role.
--
-- The second condition is ordinary scoping. When no tenant is set the equality
-- is null, which is not true, so an unauthenticated connection sees nothing.
-- The relaxed branch is what the layer switch panel turns on, and because it
-- sits inside the real tenant clause no toggle can widen it that far.
drop policy if exists trades_read on trades;
create policy trades_read on trades for select using (
    not app_is_real_tenant(tenant_id)
    and (tenant_id = app_current_tenant() or app_rls_relaxed())
);

drop policy if exists documents_read on documents;
create policy documents_read on documents for select using (
    not app_is_real_tenant(tenant_id)
    and (tenant_id = app_current_tenant() or app_rls_relaxed())
);

drop policy if exists doc_chunks_read on doc_chunks;
create policy doc_chunks_read on doc_chunks for select using (
    not app_is_real_tenant(tenant_id)
    and (tenant_id = app_current_tenant() or app_rls_relaxed())
);

-- The wall is public, so any run that has not been moderated away is readable.
-- Writing a run for a tenant that is not yours is not.
drop policy if exists runs_read on runs;
create policy runs_read on runs for select using (not hidden);

drop policy if exists runs_insert on runs;
create policy runs_insert on runs for insert with check (tenant_id = app_current_tenant());

drop policy if exists runs_update on runs;
create policy runs_update on runs for update
    using (tenant_id = app_current_tenant())
    with check (tenant_id = app_current_tenant());

drop policy if exists steps_read on steps;
create policy steps_read on steps for select using (
    exists (select 1 from runs r where r.id = steps.run_id and not r.hidden)
);

drop policy if exists steps_insert on steps;
create policy steps_insert on steps for insert with check (
    exists (select 1 from runs r where r.id = steps.run_id and r.tenant_id = app_current_tenant())
);

-- Grants for the unprivileged API role. Deliberately no delete anywhere, and
-- no update outside runs. There is no write path to trades at all, in any
-- tenant, which is what makes the real tenant read only structurally rather
-- than by scoping.
grant usage on schema public to bma_app;

grant select on tenants, users, trades, documents, doc_chunks to bma_app;
grant select, insert, update on runs to bma_app;
grant select, insert on steps to bma_app;

grant execute on function app_current_tenant() to bma_app;
grant execute on function app_rls_relaxed() to bma_app;
grant execute on function app_is_real_tenant(uuid) to bma_app;
