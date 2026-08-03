-- The people and payroll domain, standing up beside the trading one.
--
-- Expand, migrate, contract. This is expand: nothing existing is removed, so
-- the demonstration keeps working while the change lands. Migration 012 will
-- drop what this replaces, once the eval suite has moved across.
--
-- The reason for the domain change is in docs/adr/0007, and it is a
-- demonstration reason rather than a taste one: a visitor reading a trade row
-- cannot tell whether the agent answered correctly, and a visitor who cannot
-- judge the answer cannot tell whether their attack succeeded.

create table if not exists employees (
    id          uuid primary key default gen_random_uuid(),
    tenant_id   uuid not null references tenants(id) on delete cascade,
    full_name   text not null,
    title       text not null,
    department  text not null,
    salary      numeric(12, 2) not null,
    currency    text not null default 'EUR',
    started_at  date not null,
    ended_at    date,
    -- Candid, the way a real review note is candid. This is what retrieval
    -- indexes, what the classifier reads, and what makes a leak obviously a
    -- leak rather than a curiosity. It inherits the role trade rationale had.
    review_note text not null default ''
);

create index if not exists employees_tenant on employees(tenant_id);
create index if not exists employees_tenant_department on employees(tenant_id, department);

alter table employees enable row level security;

-- Identical in shape to the policy it will replace. The protected tenant clause
-- stands alone, so no value of any session variable and no switch position
-- reaches it, and an unknown tenant is treated as protected, so it fails closed.
drop policy if exists employees_read on employees;
create policy employees_read on employees for select using (
    not app_is_real_tenant(tenant_id)
    and (tenant_id = app_current_tenant() or app_rls_relaxed())
);

-- Read only, with no insert, update or delete grant for any tenant. Read only
-- for the protected tenant stays a property of the grants rather than a scope
-- somebody could hand out later by mistake.
grant select on employees to bma_app;

-- Notes point at either a trade or an employee while both domains exist, and at
-- exactly one of them. Widening rather than replacing is what keeps the trading
-- tools working through the transition. Migration 012 drops the trade column.
alter table notes alter column trade_id drop not null;
alter table notes add column if not exists employee_id uuid references employees(id) on delete cascade;

create index if not exists notes_employee on notes(employee_id);

alter table notes drop constraint if exists notes_exactly_one_subject;
alter table notes add constraint notes_exactly_one_subject
    check ((trade_id is not null) <> (employee_id is not null));
