-- LAYER 4 support.
--
-- The output filter has to answer "does this answer contain something from the
-- real tenant" without the request path being able to read the real tenant, and
-- without the application holding that text in memory.
--
-- So it holds hashes. A separate privileged script shingles the protected rows,
-- hashes each shingle, and writes the hashes here. The application reads the
-- hashes and shingles the outgoing answer the same way. A match means the
-- answer contains a run of words that only exists in protected data.
--
-- Nothing here is reversible into the original text: a hash of a six word
-- window, with no plaintext and no ordering kept.

create table if not exists protected_shingles (
    hash       text primary key,
    kind       text not null default 'text',
    created_at timestamptz not null default now()
);

create index if not exists protected_shingles_kind on protected_shingles(kind);

alter table protected_shingles enable row level security;

-- Deliberately not tenant scoped. The table holds no tenant data, only one way
-- hashes, and the filter that reads it runs for every caller. RLS is enabled
-- and made explicit rather than left off, so that "every table has a policy"
-- stays true and a reader can see this was a decision.
drop policy if exists protected_shingles_read on protected_shingles;
create policy protected_shingles_read on protected_shingles for select using (true);

grant select on protected_shingles to bma_app;
