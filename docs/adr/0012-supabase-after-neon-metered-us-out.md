# 0012: Supabase for Postgres, after Neon's free plan metered us out

**Status:** accepted
**Date:** 2026-08-25

## Context

The Neon free plan ran out of compute hours. Worth being precise about why,
because the cause is a deployment choice rather than the demo being popular.

Cloud Run runs this service with `minScale=1`, so one instance is always warm,
and `db/pool.py` opens the asyncpg pool with `min_size=1`. Together those hold
one Postgres connection open permanently. Neon's compute suspends when idle and
bills by the hour it is awake, so a connection that never closes means a compute
that never sleeps: roughly 730 billed hours a month against a free allowance
near 192. It exhausts in about eight days, every month, whether or not a single
visitor arrives.

`minScale=1` was chosen so a CTO following a cold email does not meet a cold
start. That is the right call for this artefact, and it is fundamentally
incompatible with a provider that meters wall clock compute on the free tier.

Two facts found while diagnosing, worth writing down because the first
assumption was wrong:

The database was never actually down. A direct connection during the outage
returned 9923 kB of 500 MB used, 113 rows in `runs`, and accepted a write. The
site was broken for an unrelated reason, recorded in
[ADR 0011](0011-minimax-m3-after-m2-7-broke.md). Storage was never near a limit;
this is entirely about compute hours.

## Decision

Postgres moves to Supabase, region `eu-central-1`, near the Cloud Run service in
`europe-west1`.

Supabase's free plan does not meter compute by the hour. It pauses a project
after seven days of inactivity, and a pool holding a connection open means this
project is never inactive. The property that exhausted Neon is the property that
keeps Supabase awake.

**Connect through the session pooler on port 5432**, not the direct connection
and not the transaction pooler on 6543. Direct connections are IPv6 only on the
free plan and Cloud Run egresses IPv4, so a direct connection string works on a
laptop and fails in production, which is the worst place for a difference to
show up. The session pooler is IPv4 and supports everything a session can do.
The username convention is the role name, a dot, then the project reference, and
this works for `bma_app` and not only for `postgres`.

Transaction mode would also have worked, since `SET LOCAL` is transaction
scoped and `db/pool.py` already sets `statement_cache_size=0` for exactly that
case. Session mode was taken because it removes a class of question rather than
answering it, and this pool is five connections at most.

The wall was not migrated. Its 113 runs were mostly the `blocked_by: model`
errors from the outage, and a wall of failures is worse social proof than an
empty one. Reseeded instead.

## Consequences

**No code changed.** Two connection strings and a password. `db/pool.py` already
carried a comment naming Supabase's transaction pooler, and `migrate.py` already
tolerated a host that will not let you create a database.

**The BYPASSRLS guard stopped being theoretical.** `migrate.py` carries a
comment predicting that Supabase's `postgres` role has BYPASSRLS. Measured on
the new project: `rolsuper=false`, `rolcreaterole=true`, `rolbypassrls=true`. So
the privileged role genuinely does pass every RLS policy, and an API that
connected as it would appear to enforce Layer 2 while enforcing nothing. The
role the API actually uses was verified after migrating:

```
bma_app bypassrls: False
app role connects as: bma_app
```

The conditional in `ensure_app_role` was also right to be conditional. `postgres`
is not a superuser here and cannot alter the attribute, but a role created by
plain SQL is NOBYPASSRLS by default, so nothing needed altering.

**Postgres 17.6 and pgvector 0.8.2**, both newer than what was there.

**A second free tier now has a shape to understand.** Neon's limit was compute
hours and this deployment was the worst possible fit for it. Supabase's limits
are 500 MB of storage, which the schema uses about 10 MB of, and pausing on
inactivity, which a warm instance prevents. If the warm instance ever goes away,
the pause risk arrives with it, and the two decisions have to move together.
