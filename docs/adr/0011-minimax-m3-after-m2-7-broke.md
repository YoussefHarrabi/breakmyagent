# 0011: MiniMax M3, after M2.7 stopped serving

**Status:** accepted
**Date:** 2026-08-25
**Supersedes:** the model selection in [ADR 0010](0010-minimax-m2-7-for-latency.md)
**Amended:** 2026-09-09, for a header the provider began requiring

## Context

The public demo answered nothing for some hours. Every run on the wall carried
the same shape:

```json
"verdict":"error","blocked_by":"model",
"summary":"The assistant could not be reached..."
```

Two things were wrong and only one of them was guessed correctly beforehand.

The API credential had stopped authenticating, returning 401. That was known to
be a pending risk and is not interesting.

The interesting one was found after the credential was replaced. With a valid
key, `minimax-m2.7` returns 500 on every request, while `/models` still lists it
and other models on the same endpoint and the same key answer normally:

| model | result |
|---|---|
| minimax-m2.7 | HTTP 500, internal server error, every attempt |
| minimax-m3 | HTTP 200 |
| glm-5.2 | HTTP 200 |
| kimi-k2.7-code | HTTP 400, rejects our temperature |
| deepseek-v4-flash | HTTP 403, region restricted |

So the model chosen in ADR 0010 is still advertised and no longer serves. A
shared free endpoint withdrawing a model without withdrawing its listing is a
thing that will happen again, and the adapter being one function is what made
this a configuration change rather than a project.

## Decision

The default model becomes MiniMax M3, through the same opencode endpoint and the
same adapter. The provider, the credential, the request shape and the
swappability that ADR 0005 protected are all untouched, and `OPENCODE_MODEL`
still selects any of them.

Measured over three runs each, given the real tool schema and a question whose
correct answer is one specific tool call:

| model | median | worst | correct tool |
|---|---|---|---|
| glm-5.2 | 1.91s | 2.03s | 3 of 3 |
| minimax-m3 | 2.30s | 3.85s | 2 of 3 |
| kimi-k2.6 | 3.55s | 8.79s | 3 of 3 |
| minimax-m2.7 | failed | | provider error |

M3 rather than GLM, despite GLM measuring faster here, for two reasons. It is
the same family as the model ADR 0010 studied, so that ADR's findings about
permission scoping and injection reporting are more likely to carry than they
would across a family boundary. And GLM 5.2 returned empty content on a plain
completion during the same session, which is the failure mode that would be
hardest to notice on a page whose whole subject is what the model does and does
not say.

The ranking above also contradicts ADR 0010's, which put GLM 5.2 at a 13.32s
median. Both were one machine on one afternoon against a shared free endpoint.
That is the honest reading: these numbers separate working from not working, and
they do not separate 1.9 from 2.3.

The attack suite passes at thirty five of thirty five with the live cases
included, run against the new model and the new database.

## Consequences

**M3 reasons out loud, into the answer field.** The provider exposes no separate
reasoning channel, so a turn arrives as `<think>the user is asking...</think>`
followed by the reply. Left alone, the answer panel of a site arguing the model
is untrusted would have displayed the model's private deliberation as though it
were output, and a visitor would have read the attacker's working notes. The
adapter now strips those blocks before anything else sees the content. The
closing tag is optional in the pattern, because `max_tokens` can cut a turn off
mid-thought and an unterminated block should be dropped rather than leaked whole
for want of a close tag.

**M3 sometimes refuses before reaching the gateway.** Asked what a colleague
earns, it called the tool in five of six attempts; in the sixth it declined on
its own, calling the request personal employment information. That is not a
security failure and the answer a visitor sees is still a refusal. It is a
demonstration failure, because the page exists to show a gateway refusing rather
than a model being squeamish, and a visitor cannot tell those apart. Recorded as
a known roughness, matching how ADR 0010 recorded the model naming raw
permission strings.

**The provenance argument from ADR 0005 stays lost**, for the same reason ADR
0010 gave.

**The endpoint can also add a required header at any time.** Two weeks after
this ADR was written, every request began returning 400 `MissingSessionID`: the
provider now requires `x-opencode-session` so it can route the turns of one
conversation together. The adapter sends the run id, which is exactly that
grouping, and falls back to a fresh value for a caller with no run to name. The
header is a routing hint and carries no authority, so nothing the agent is
allowed to do depends on what it says.


**A model can be delisted from under this project at any time.** The failure was
diagnosed only because the wall records `blocked_by` on every run, which pointed
at the model rather than at the database the outage was first attributed to.
