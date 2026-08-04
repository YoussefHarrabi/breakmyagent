-- One plain sentence per run, stored beside the verdict it explains.
--
-- Derived from the steps rather than from anything the database knows, so it
-- could be recomputed on read instead. It is stored because the wall lists
-- fifty runs at a time and computing a sentence per run would mean fetching
-- every step of every one of them to render a list.
--
-- Nullable, and every reader tolerates null. Runs recorded before this exists
-- keep their trace, which is the evidence, and simply have no headline over it.

alter table runs add column if not exists summary text;
