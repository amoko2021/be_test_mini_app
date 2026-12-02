-- Migration: Clean up unused hourly tournament and ticket prediction data
-- Description:
--   1. Delete hourly tournament predictions (tournament_id IS NOT NULL)
--   2. Delete ticket-based predictions (using_ticket = TRUE)
--   3. Drop foreign key constraint and tournaments table
--   4. Reset unused ticket balances on users to 0 (keeping column for API compatibility)

BEGIN;

-- 1. Remove unused prediction rows from disabled features
DELETE FROM predictions WHERE tournament_id IS NOT NULL;
DELETE FROM predictions WHERE using_ticket = TRUE;

-- 2. Remove tournaments foreign key & table (keeping predictions.tournament_id as NULL for compatibility)
ALTER TABLE predictions DROP CONSTRAINT IF EXISTS predictions_tournament_id_fkey;
DROP INDEX IF EXISTS idx_predictions_tournament_id;
DROP TRIGGER IF EXISTS update_tournaments_updated_at ON tournaments;
DROP TABLE IF EXISTS tournaments CASCADE;

-- 3. Reset unused ticket counts on users (keeping users.ticket column defaulting to 0)
UPDATE users SET ticket = 0 WHERE ticket IS DISTINCT FROM 0;

COMMIT;
