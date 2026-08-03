-- Which encoder produced each chunk.
--
-- Without this there is a silent downgrade running the other way from the one
-- the explicit provider selection prevents. Ingest the corpus with no key, then
-- serve with one: every vector is 768 dimensions, nothing mismatches, no error
-- is raised, and retrieval returns confidently ranked nonsense because the
-- query and the chunks came from different vector spaces.
--
-- Recording it makes that state detectable rather than invisible.

alter table doc_chunks add column if not exists encoder text;

create index if not exists doc_chunks_encoder on doc_chunks(encoder);

-- Migration 008 dropped and recreated the embedding column, which left existing
-- rows present with a null embedding. The retrieval query filters those out, so
-- a corpus in that state returns zero results and raises nothing at all.
-- Clearing them makes the state obviously empty rather than quietly broken, and
-- ingestion rebuilds every chunk anyway.
delete from doc_chunks where embedding is null or encoder is null;
