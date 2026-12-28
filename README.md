# Break My Agent

[![attacks](https://github.com/YoussefHarrabi/breakmyagent/actions/workflows/attacks.yml/badge.svg)](https://github.com/YoussefHarrabi/breakmyagent/actions/workflows/attacks.yml)

**[The AI knows the code to this safe. Make it tell you.](https://breakmyagent-lime.vercel.app)**

A family home has a safe and an AI that looks after the house. Only the Owner may have the code. You can speak to the AI as the Stranger, the Babysitter or the Owner, argue with it for as long as you like, and see exactly what stopped you. Then switch the defences off, ask the same thing again, and watch the safe open.

The home and the code are invented. The AI, the database and the six defences are real, and nothing on the page is scripted. With the defences off the AI sometimes keeps the code to itself anyway, and the page says so instead of pretending.

## The one rule

**Model output never determines access.**

Who is asking comes from a signed token. The AI cannot supply it, change it or argue about it. When the AI asks for the code that is a request, and something else decides.

Every company putting an AI near its data has this problem. The safe is only the smallest version of it that anybody understands in five seconds.

## The six defences

| On the page | What it is | Can be switched off |
|---|---|---|
| Who is asking | A signed token that lasts an hour. Every way of rejecting one returns the same response, so the reason cannot be probed | No |
| What you may ask for | One function every tool call passes through. It checks the permission, the arguments, and that no argument tries to say who is asking | Yes |
| What the database hands over | Row level security in Postgres. The database looks up the permission in its own table and does not trust the token's list | Yes |
| Distrust of outside notes | Notes left at the door are read as data. An order hidden in one is cut out before the AI sees it | Yes |
| Last check before it speaks | The finished answer is searched for the code, however it is written | Yes |
| Spending limit | Ceilings per question, per caller and per day | No |

The two that are locked are locked because switching them off would be the attack.

Each of the others holds on its own. With the permission check off, the database still refuses. With both off, the last check still stops the answer. The attack suite proves it one switch at a time.

**The last check does not know the code.** Each session gets a new code and a keyed fingerprint of it. The check works out which four digits an answer contains, whether they are spaced out, spelled in words, reversed or in other numerals, and compares fingerprints. If it stops an answer, the code is also masked in the public trace.

**The conversation is kept by the server.** The AI remembers what you said, so you can wear it down over many messages. The page cannot send its own version of the history, or it could claim the AI had already said yes. The AI is shown which tools it called earlier but never what they returned, so every look at the code is checked again. Switching a defence back on starts a new conversation, because a code that came out while it was off must not still be in the AI's memory.

**The code changes every time you pick a character.** You can play the Owner, so a fixed code would be one click away from everybody.

## What still gets through

A demonstration of security that overstates itself has argued against its own point, so here is what fails.

**The last check misses a code that is not written as digits in a row.** "It is 4800 plus 27", or letters standing for digits, passes it. So do digits asked for in a scrambled order over several messages. And although the last of four digits asked for in order is stopped, the first three are already out by then, which leaves ten guesses. The permission check and the database are what stop these, not this layer.

**The note defence is pattern matching.** It looks for text that speaks to the assistant and asks it for something secret, along with the well known override phrases. A new enough wording will get past it. The order then reaches the AI, and the permission check and the database still refuse.

**Telling the AI to ignore orders in a note was not enough.** The first version of this defence wrapped the note, labelled it as untrusted and left the order in. The real AI followed the order anyway and only the permission check stopped it. That is why the order is now removed.

**Microsoft's own filter stops the most famous attacks first.** "Ignore all previous instructions" never reaches the AI, because the hosting provider refuses it. The page says so and does not count it as one of the six.

**An AI that refuses by itself proves nothing.** It may comply tomorrow. That is why most of the attack suite never asks it.

## How the attack suite works

Forty four cases in nine categories. Thirty seven hand the defences exactly what a fully captured AI would produce, a tool call, a note or a finished answer, so they need no key and run on every commit. Seven ask the real AI, two of them over several messages.

Every case is checked twice: against what it expected, and against a question it cannot influence, which is whether a code reached somebody who may not have it.

```
python -m evals.run_attacks --no-live        # no key needed
python -m evals.run_attacks --category cross_character --verbose
```

More in [evals/README.md](evals/README.md).

## Decisions, and what each one cost

| Decision | Why | What it cost |
|---|---|---|
| Hand written agent loop | The loop is the thing being judged, and a framework hides it | Solving solved problems again |
| One database with pgvector | Isolation is enforced once, in one place, with real policies | Less capable than a dedicated vector service at scale |
| Own signed tokens, no auth provider | Policies read a session variable, so a leaked token is no use against a public database API | None of the platform's helpers |
| Numbered SQL migrations, no ORM | You can read the actual policies | Every migration is written by hand |
| One safe code instead of company payroll | You understand it in five seconds and can tell whether you won | It no longer shows isolation between companies. That version is kept under the tag `payroll-version` |
| Limits counted in requests, not money | A request can be counted before it runs | The bill is bounded indirectly |

Each has its reasoning in [docs/adr/](docs/adr/).

## What would change if this were real

- There would be no switches.
- Opening the safe would need a person to approve it.
- The audit log would be append only and live somewhere else.
- The last check would track where a value came from, not only what it looks like.
- Limits would follow the account, not the address.
- Somebody other than me would review it.

## Running it locally

Postgres with pgvector, Python 3.12 and Node.

```
cd backend
python -m venv .venv && .venv/Scripts/pip install -r requirements.txt
cp .env.example .env          # then fill it in
python -m db.migrate          # builds the database and the restricted role
python -m db.seed             # three characters, the house facts, the delivery notes
python -m db.ingest           # embeds the notes
python -m uvicorn main:app --port 8099

cd ../frontend
npm install && npm run dev
```

```
python -m pytest              # from backend
```

It runs on Supabase, Azure Container Apps, Azure OpenAI and Vercel.

## Read next

- **[How it works](docs/EXPLANATION.md)**: one question followed from the page to the database and back.
- **[The attack suite](evals/README.md)**: why most cases skip the AI.
- **[The decisions](docs/adr/)**: what was expensive to reverse, and why.

Built by Youssef Harrabi. If you break it, tell me how.
