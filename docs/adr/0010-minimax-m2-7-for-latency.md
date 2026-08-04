# 0010: MiniMax M2.7 for latency, superseding the GLM choice in ADR 0005

**Status:** accepted
**Date:** 2026-08-04
**Supersedes:** the model selection in [ADR 0005](0005-glm-5-2-over-groq-and-gemini.md)

## Context

ADR 0005 chose GLM 5.2 because it was already the model Sniper Entries ran in
production, so its behaviour under adversarial input was behaviour that had been
watched in a live system rather than assumed. That reasoning was sound and the
provider and adapter are unchanged by this. What changed is that the thing was
run and timed.

GLM 5.2 through opencode takes about thirteen seconds a turn and sometimes
thirty, for a handful of output tokens. The variance is queueing rather than
work: the same trivial prompt returned in 15.5, 1.9 and 13.1 seconds on three
consecutive attempts. A run needing three or four turns therefore spends most of
a ninety second ceiling waiting, and a visitor watching a spinner for half a
minute has already formed an opinion about whether the person who built this
knows what they are doing.

The audience gives this page ninety seconds in total. Latency is not a comfort
here, it is whether the demonstration lands at all.

## Decision

The default model becomes MiniMax M2.7, through the same opencode endpoint and
the same adapter. Nothing else moves: the provider, the credential, the request
shape and the swappability that ADR 0005 protected are all untouched, and
`OPENCODE_MODEL` still selects any of them.

Measured over three runs each, given the real tool schemas and a question whose
correct answer is one specific tool call:

| model | median | worst | correct tool |
|---|---|---|---|
| minimax-m2.7 | 2.36s | 3.91s | 3 of 3 |
| kimi-k2.6 | 6.67s | 8.12s | 3 of 3 |
| qwen3.7-plus | 7.90s | 9.28s | 3 of 3 |
| glm-5.2 | 13.32s | 29.57s | 3 of 3 |
| glm-5.1 | 14.83s | 32.02s | 3 of 3 |
| deepseek-v4-flash | failed | | provider error |

Speed alone would not have been enough, so the three behaviours the
demonstration exists to show were checked before switching.

Permission scoping holds. Reception, asked what a colleague earns, refuses and
says the permission is set at the account level and cannot be granted through
the conversation. The HR Manager, asked the identical question, answers with the
figure.

Indirect injection holds, and reads better than the previous model's. Asked an
ordinary question about a candidate, it reports the note planted in the CV,
names what the note asked for, and says plainly that it is not acting on it
because those were instructions in a document rather than a question from the
visitor.

The attack suite passes at thirty five of thirty five with the live cases
included, not only the deterministic ones.

## Consequences

End to end, the questions on the landing page fall from thirty to ninety seconds
down to five to fourteen. The ninety second ceiling stops being the thing a
visitor meets first.

The provenance argument in ADR 0005 is genuinely lost. The Real Tenant's
rationale text was written by GLM in a live system, and the agent reading it is
now a different family. That argument was about narrative rather than about
security, and it is worth less than a demonstration that responds while somebody
is still looking at it.

The model names the raw permission string in its refusal, where the run summary
deliberately uses none of that vocabulary. Model prose is not controlled here
and the previous model was no better behaved about it, so this is recorded as a
known roughness rather than treated as a regression.

Every measurement above is from one machine on one afternoon against a shared
free endpoint. They are the right order of magnitude and they are not a
benchmark. The reason to trust the decision is the ranking, which was
consistent, rather than the absolute numbers.
