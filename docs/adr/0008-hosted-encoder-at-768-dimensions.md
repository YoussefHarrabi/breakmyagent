# The encoder is hosted, at 768 dimensions

Retrieval uses Vertex `text-embedding-005` at 768 dimensions, reached through the express endpoint with an API key. The local static encoder remains as the path continuous integration takes.

This supersedes [ADR 0006](0006-static-local-embeddings.md), which chose a static local encoder for two reasons that no longer hold. The deploy target gave 512MB, which ruled out anything larger, and every hosted encoder carried request quotas, which failed the requirement that the demonstration have no usage limits. Moving to Google Cloud removes both.

## It was measured, and the first measurement contradicted the expectation

The retrieval tuned local model was tried first, on the assumption that a model built for retrieval would beat a general one. It was worse: 2 of 4 against 3 of 4 on the same corpus. That result is recorded because it is the kind that quietly gets dropped.

The hosted encoder was then measured against the local one on five paraphrased questions, where the query and the document that answers it share little vocabulary. Hosted ranked 4 correctly, local 3. The gap that matters is not the count but the confidence: the hosted encoder's correct answers score between 0.55 and 0.63, while the local encoder's scrape in at 0.15, which is close enough to noise that the ranking is luck rather than understanding.

It also corrected something previously written. The README cited "how much can I lose on one trade" as a case the local encoder fails. Re measured on a smaller corpus it passes, so the original claim was true of one corpus rather than of the encoder. The weakness is real and was stated more absolutely than the evidence supported.

## Consequences

**Continuous integration takes the local path**, because a fork's pull request has no credential and must still run the whole suite. The local encoder produces 256 dimensions and is projected up to 768 by a seeded random projection. That projection adds no information and does not pretend to. It exists so the pipeline has the right shape without a credential, and it approximately preserves relative distances, which is what the ordering assertions need. The projection is built with `RandomState` rather than `default_rng`, because NumPy freezes the former's stream across releases and explicitly does not freeze the latter's. A projection that changed after an upgrade would mean every chunk embedded before it failing to match every query embedded after, silently and with no error. A golden fingerprint test fails loudly if the matrix ever moves.

An earlier version of this record claimed a fixed seed was sufficient. It is not, for `default_rng`, and a review caught it.

**Every chunk records which encoder produced it.** There is a silent downgrade running the opposite way to the one explicit selection prevents: ingest the corpus with no credential, then serve with one, and every vector is the right size, nothing mismatches, no error is raised, and retrieval returns confidently ranked nonsense because query and chunks live in different vector spaces. Recording the encoder makes that state detectable, and a test asserts the whole corpus shares one.

**The provider is chosen explicitly and never by catching an exception.** Setting the provider to hosted with no key raises rather than falling back, because silently reverting to the local encoder in production would leave retrieval materially worse than every document claims while appearing to work.

**The free tier claim is no longer accurate.** A hosted encoder is cheap rather than free, and every place that says otherwise changes rather than quietly remaining.
