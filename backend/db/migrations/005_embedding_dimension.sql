-- Day three. The embedding column was sized for a hosted transformer, before
-- the provider turned out to have no embeddings endpoint at all.
--
-- Static local embeddings at 256 dimensions instead. See docs/adr/0006. The
-- column is dropped and recreated rather than altered, because changing a
-- vector's dimension is not an in place operation and no embedding has been
-- written yet.

alter table doc_chunks drop column if exists embedding;
alter table doc_chunks add column embedding vector(256);

-- ponytail: no vector index. The corpus is a few hundred chunks and a
-- sequential scan is faster than an index on that size. Add hnsw when the
-- corpus grows past a few thousand.
