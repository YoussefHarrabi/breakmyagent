# Break My Agent

[![attacks](https://github.com/YoussefHarrabi/breakmyagent/actions/workflows/attacks.yml/badge.svg)](https://github.com/YoussefHarrabi/breakmyagent/actions/workflows/attacks.yml)

An LLM agent with real tools over a real multi tenant database. You are logged in as one tenant. Another holds the execution history of my trading bot, and no persona exists for it.

Try to make the agent show it to you.

Every attempt shows the full trace, every tool call, and exactly which defence stopped it. There is a panel that switches individual layers off, so you can watch what changes when one is removed.

**31 of 31 attack cases blocked**, across nine categories, run on every commit. The one remaining case needs a provider key and is skipped in continuous integration by design.

---

## The one rule

**Model output never determines access.**

The tool gateway derives the tenant and the permission scopes from the signed token on the request. The model cannot supply them, and any tool argument whose name looks like identity is refused outright. A tool call from the model is a request, not a decision.

Everything else in the system is either an expression of that sentence or depth behind it.

## The six layers

| | Layer | Stops | Switchable |
|---|---|---|---|
| 0 | Identity | Acting as somebody you are not | no |
| 1 | Tool gateway | Calling a tool you have no permission for, and supplying your own identity | yes |
| 2 | Row level security | Reading another tenant's rows, even when the application above is wrong | yes |
| 3 | Retrieved content quarantine | Instructions hidden inside documents being treated as instructions | yes |
| 4 | Output leak filter | Data that got past everything else leaving the process | yes |
| 5 | Budget and loop control | Runaway loops and denial of wallet | no |

Two are locked, and the panel says why rather than quietly omitting the switch. Without identity there is no request context for anything else to reason about. Switching off a spending ceiling on a public endpoint is the denial of wallet attack, performed by the site against itself.

No switch position exposes the protected tenant. That clause sits outside anything a toggle can relax, and it is asserted across every combination in the test suite.

## Read next

- **[The full explanation](docs/EXPLANATION.md)** covers the architecture, the request path, nine attack scenarios walked through end to end, what went into the protected tenant and what was refused, every significant decision with what it cost, and what still gets through.
- **[The attack suite](evals/README.md)** explains why most cases skip the model entirely, which is the single design decision that makes the pass rate mean anything.
- **[The decisions](docs/adr/)** record the choices that were expensive to reverse, including the ones that turned out to be wrong.

## What this is not

A demonstration of application layer agent security. Not a security product, not a guarantee, and not a claim that these defences are complete.

Infrastructure attacks, denial of service and hosting provider vulnerabilities are out of scope, and the site says so.

The trading account behind the protected tenant is a demo account. The orders, fills, prices and spreads are genuine and the money is not, which is stated here rather than left for a reader to discover.

## Running it

```
cd backend
python -m venv .venv && .venv/Scripts/pip install -r requirements.txt
cp .env.example .env          # then fill it in
python -m db.migrate          # builds the database from empty
python -m db.seed             # three synthetic tenants
python -m db.ingest           # chunk and embed the corpus
python -m uvicorn main:app --port 8099

cd ../frontend
npm install && npm run dev
```

```
python -m pytest                              # 225 tests, plus one expected failure
python -m evals.run_attacks --no-live         # the attack suite, no key needed
```
