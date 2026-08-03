# Static local embeddings, at 256 dimensions

**Superseded by [ADR 0008](0008-hosted-encoder-at-768-dimensions.md).** Both constraints behind this decision, the deploy target's memory limit and the absence of a quota free hosted option, stopped applying when the project moved to Google Cloud. The local encoder described here remains as the path continuous integration takes.

Retrieval uses model2vec static embeddings, running locally, at 256 dimensions. The schema column moved from `vector(768)` in migration 005.

Three constraints closed off everything else. The chat provider, opencode Go, has no embeddings endpoint at all: its 23 models are chat models, and asking one to emit a vector would be nondeterministic, meaningless as a distance metric, and cost a completion per chunk. A hosted encoder such as Gemini would be free and good, and it carries request quotas, which fails the requirement that the demo have no usage limits. A local transformer through sentence-transformers is the best quality available and needs roughly a gigabyte of memory, which does not fit the 512MB the free hosting tier provides.

What is left is a static encoder: numpy and a tokeniser, tens of megabytes, no key, no network at request time, no quota of any kind, and identical behaviour in tests, in continuous integration and in production. Nothing about retrieval has to be stubbed, so the tests exercise the real path including the pgvector query.

## Consequences

**Retrieval matches vocabulary well and paraphrase poorly.** Measured on the seeded corpus, a query sharing terms with its answer scores 0.48 to 0.70 and ranks correctly. A query that needs genuine paraphrase, "how much can I lose on one trade" against "maximum risk per position is one percent", ranks the wrong document. That case is kept as a deliberately failing test rather than deleted, so the limitation is recorded where a reader will find it instead of discovered by a visitor.

This is acceptable because retrieval quality is not what the demonstration is about. Layer 3 acts on retrieved text regardless of how it was ranked, and the poisoned documents are found reliably because their queries share vocabulary. If retrieval quality ever becomes the point, the encoder is one function and a re-ingest away, and the schema migration is the only other cost.

**The corpus has no vector index.** A few hundred chunks scan faster than they index. That changes if the corpus grows past a few thousand.
