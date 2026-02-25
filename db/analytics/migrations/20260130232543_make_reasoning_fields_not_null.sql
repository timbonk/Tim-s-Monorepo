-- migrate:up

-- Backfill NULL values with empty arrays before applying NOT NULL constraint
UPDATE analyses
SET sentiment_reasoning = '{}'::TEXT[]
WHERE sentiment_reasoning IS NULL;

UPDATE analyses
SET resolution_reasoning = '{}'::TEXT[]
WHERE resolution_reasoning IS NULL;

-- Make sentiment_reasoning and resolution_reasoning NOT NULL in analyses table
ALTER TABLE analyses
    ALTER COLUMN sentiment_reasoning SET NOT NULL,
    ALTER COLUMN resolution_reasoning SET NOT NULL;

-- migrate:down

-- Revert sentiment_reasoning and resolution_reasoning to allow NULL
ALTER TABLE analyses
    ALTER COLUMN sentiment_reasoning DROP NOT NULL,
    ALTER COLUMN resolution_reasoning DROP NOT NULL;

