-- migrate:up

-- Allow NULL agent_version for draft agents (which have no published version).
-- The analytics client already returns None for drafts via to_pg_agent_version(),
-- but the NOT NULL constraint causes insert failures.
ALTER TABLE conversations
    ALTER COLUMN agent_version DROP NOT NULL;

-- migrate:down

-- Backfill NULLs before restoring the constraint
UPDATE conversations
SET agent_version = 0
WHERE agent_version IS NULL;

ALTER TABLE conversations
    ALTER COLUMN agent_version SET NOT NULL;
