-- Which defences the visitor had switched off, recorded with the run.
--
-- A recorded run used to be served without it. Open one where the visitor had
-- thrown the row level security switch and the trace shows another company's
-- employees in full, with nothing on the page saying the reader had asked for
-- that. An uncontextualised list of somebody else's staff returned to this
-- login reads as a breach report, and the demonstration was supplying the
-- alarming half of the evidence and withholding the exonerating half.
--
-- Nullable on purpose, and null does not mean none. Runs recorded before this
-- column existed genuinely do not know, and the interface says so rather than
-- claiming every defence was on. An empty array means every defence was on and
-- is a different fact from null.
--
-- Not derivable from the steps: relaxing a layer changes what a tool returns,
-- it does not add a step saying so. It has to be written down at the start of
-- the run or it is lost.

alter table runs add column if not exists relaxed text[];
