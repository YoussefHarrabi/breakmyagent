-- LAYER 5 support, the part that bounds the day rather than the run.
--
-- Rate limiting needs to tell callers apart. It stores a salted hash of the
-- address rather than the address, because the alternative is keeping a log of
-- who visited a public demo, and nothing here needs that. The hash is enough to
-- count, and useless for anything else.

alter table runs add column if not exists client_hash text;

create index if not exists runs_client_recent on runs(client_hash, created_at desc);
create index if not exists runs_created_day on runs(created_at desc);
