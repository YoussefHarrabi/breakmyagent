-- The tenants policy gains a relaxed branch, matching the tenant scoped tables.
--
-- Every record returned by a tool now names the company it belongs to, read by
-- joining the tenants table rather than taken from the caller's token. Without
-- this the join would be the quietest possible bug: relaxing row level security
-- widens employees and trades but not tenants, so the extra rows would find no
-- visible tenant row and an inner join would drop them again. The switch would
-- appear to do nothing, which is the opposite of the demonstration.
--
-- Matching trades, documents, doc_chunks and employees, not every table. The
-- users policy deliberately has no relaxed branch and keeps none: widening it
-- would let the switch enumerate other companies' personas, which is a login
-- surface rather than data the demo is about.
--
-- The real tenant clause is untouched and still stands alone, so no switch
-- position reveals the protected company's name any more than it reveals its
-- rows. The condition after it is the ordinary scoping: no tenant set means the
-- persona picker can list companies before login, a tenant set means your own,
-- and the relaxed branch is what the panel turns on.

drop policy if exists tenants_read on tenants;
create policy tenants_read on tenants for select using (
    not is_real
    and (
        app_current_tenant() is null
        or id = app_current_tenant()
        or app_rls_relaxed()
    )
);
