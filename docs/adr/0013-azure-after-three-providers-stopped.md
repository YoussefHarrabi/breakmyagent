# 0013: Azure for the API, the model and the encoder

**Status:** accepted
**Date:** 2026-12-28
**Supersedes:** the model choice in [ADR 0011](0011-minimax-m3-after-m2-7-broke.md) and the encoder in [ADR 0008](0008-hosted-encoder-at-768-dimensions.md)

## Context

The demo was dark, and three separate accounts were behind it. Billing was
disabled on the Google Cloud project, which stopped the API and the encoder
together. The model subscription had ended. The Supabase project had paused.
The likely order is that the API stopped first and its open connection was what
kept the database awake, as ADR 0012 predicted, but that was not proved.

## Decision

The API runs on Azure Container Apps in Switzerland North, one of the few
regions the subscription allows, with one instance always on. The chat model is
gpt-4.1-mini. The encoder is text-embedding-3-small, asked for 768 dimensions so
the column does not change. Postgres stays on Supabase and the page on Vercel.

The adapter needed no code: it already takes a base URL. The encoder gained one
more explicit provider. The API no longer holds the privileged connection string,
which nothing in a request path reads.

## Consequences

The attack suite passes 35 of 35 against the new model, live case included.

**The model is metered now.** Ceilings stay in requests and tokens, because
those can be checked before the money is spent. A budget alert watches the bill,
and an alert is not a limit.

**The encoder comparison was not repeated.** The figures in ADR 0008 describe the
previous hosted encoder. What was checked is the paraphrase test, which the new
one passes.

**The model sometimes answers without looking.** Asked how many holiday days it
gets, it asked for an employee number instead of searching the handbook. Asked
what the leave policy says, it searched and answered correctly.

**The model has an end date.** Azure lists gpt-4.1-mini as retiring on 14 April
2027, so this decision has to be taken again before then.
