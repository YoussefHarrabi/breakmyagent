-- Drops an index added one migration ago that cannot serve either query it was
-- meant for.
--
-- search_employees matches with a leading wildcard and summarise_payroll uses
-- ilike, and a plain btree serves neither. Confirmed by asking Postgres for the
-- plan rather than by reasoning about it: both queries sequential scan with the
-- index in place. It cost writes on every insert and bought nothing.
--
-- If department filtering ever needs an index it wants a functional one on
-- lower(department), or a trigram index for the wildcard case.

drop index if exists employees_tenant_department;
