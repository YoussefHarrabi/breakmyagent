-- The contract step. Everything the project no longer is.
--
-- A new migration rather than an edit to 001 and 002, for two reasons that both
-- bite. The runner skips by filename with no checksum, so an edited migration
-- is never reapplied to a database that already ran it, leaving development and
-- production holding a table the schema files say does not exist. And the test
-- database is dropped and rebuilt every session, so the suite would go green on
-- a shape nobody else has. Adding a step is the only way both converge.
--
-- The order matters and each line is here for a reason.
--
-- Notes referencing a trade are deleted first. Dropping the column would
-- otherwise leave those rows with neither subject, and the not null below would
-- fail on data rather than on schema. Both local databases hold zero such rows,
-- so nothing would have warned.
--
-- The check constraint named exactly one of two subjects. With one subject left
-- it becomes a not null on that column, which says the same thing in the place
-- a reader looks for it and which the planner can use. A rewritten check would
-- be a second name for the same rule.
--
-- The foreign key from notes is the only object pointing at trades from
-- outside; everything else hanging off the table is a dependent that Postgres
-- removes with it. Verified from the catalogue rather than from the files:
-- policy trades_read, indexes trades_pkey, trades_tenant and trades_tenant_opened,
-- constraints trades_pkey, trades_side_check and trades_tenant_id_fkey, the
-- select grant to bma_app, and the row level security flag. None of them needs
-- its own line here. No cascade, deliberately, so that an object added later
-- fails this migration loudly instead of being swept away in silence.

-- This file is applied exactly once and is not written to be rerunnable. The
-- runner keeps a ledger and never reapplies a migration, so the if exists
-- clauses below are there to make each statement readable on its own rather
-- than to promise idempotence. Running the file twice by hand fails on the
-- line beneath, because Postgres resolves a column reference when it parses
-- the statement and not when it runs it, so no guard in the where clause can
-- save it. An earlier attempt at one was written, measured, and did not work.
delete from notes where trade_id is not null;

alter table notes drop constraint if exists notes_exactly_one_subject;
alter table notes drop column if exists trade_id;
alter table notes alter column employee_id set not null;

drop table if exists trades;
