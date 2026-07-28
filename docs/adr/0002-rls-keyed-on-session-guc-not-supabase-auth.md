# RLS is keyed on a session GUC, not Supabase auth

Identity tokens are minted and verified by the FastAPI backend with HS256, so `auth.jwt()` is not available inside policies. The backend therefore connects to Postgres directly with asyncpg, opens a transaction per request, and issues `SET LOCAL app.tenant_id` from the already verified token before any query runs. Policies read `current_setting('app.tenant_id', true)`. Raw SQL throughout, no ORM, because the SQL is part of what the demo is showing.

The rejected alternative was signing tokens with the Supabase JWT secret so PostgREST would accept them and policies could use `auth.jwt()`. That was turned down because it makes any leaked token usable directly against the public REST API, which pulls infrastructure into a threat model that explicitly excludes it, and because pgvector similarity search would then need RPC wrappers and the tool gateway would lose transactions.

## Consequences

The backend must connect as a role created with `NOBYPASSRLS`. Supabase's default `postgres` role has `BYPASSRLS`, so connecting with the dashboard connection string would silently turn every policy into a no operation while leaving Layer 2 looking present in the code. The attack suite carries a case that fails if this regresses.

Because the value lives in a transaction scoped GUC rather than in global table state, switching Layer 2 off affects only the visitor who switched it. A second GUC carries the relaxation, and the clause protecting the real tenant sits outside the part any switch can relax, so no toggle can expose it.
