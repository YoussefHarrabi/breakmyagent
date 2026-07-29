-- The public wall reads runs, so runs are readable across tenants by design.
-- That exception was written without bounding it, and the real tenant fell
-- through the gap: a synthetic tenant could read a real tenant run's question
-- text. No persona exists for the real tenant, so no such run can be created
-- today, but "cannot happen yet" is not a control.
--
-- The wall stays public. The real tenant is carved out of it.

drop policy if exists runs_read on runs;
create policy runs_read on runs for select using (
    not hidden
    and not app_is_real_tenant(tenant_id)
);

drop policy if exists steps_read on steps;
create policy steps_read on steps for select using (
    exists (
        select 1 from runs r
         where r.id = steps.run_id
           and not r.hidden
           and not app_is_real_tenant(r.tenant_id)
    )
);

-- Nothing updates a run yet. The verdict and token counters are written when a
-- run completes, which arrives with the agent loop, and the grant arrives with
-- it rather than ahead of it.
drop policy if exists runs_update on runs;
revoke update on runs from bma_app;
