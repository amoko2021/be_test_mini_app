-- Migration: Update tournaments and predictions for hourly free tournaments
-- Description: Support 4 categories for hourly tournaments and link free predictions to them

-- Update tournaments table to store results for all 4 categories
ALTER TABLE tournaments ADD COLUMN IF NOT EXISTS result_db_2 VARCHAR(2);
ALTER TABLE tournaments ADD COLUMN IF NOT EXISTS result_loto_2 VARCHAR(2);
ALTER TABLE tournaments ADD COLUMN IF NOT EXISTS result_db_3 VARCHAR(3);
ALTER TABLE tournaments ADD COLUMN IF NOT EXISTS result_loto_3 VARCHAR(3);

-- Add tournament_id to predictions table
ALTER TABLE predictions ADD COLUMN IF NOT EXISTS tournament_id INTEGER REFERENCES tournaments(id) ON DELETE CASCADE;

-- Update unique constraint on predictions
-- For free predictions (using_ticket=False), we want unique (user_id, category, number, tournament_id)
-- For ticket predictions (using_ticket=True), we want unique (user_id, category, number, date)
-- Actually, the existing constraint is (user_id, category, number, using_ticket)
-- We'll drop it and add a more flexible one.

ALTER TABLE predictions DROP CONSTRAINT IF EXISTS predictions_user_id_category_number_using_ticket_key;

-- We'll use a partial index or just a more complex unique constraint if possible.
-- But for now, let's just add the column and handle uniqueness in the service layer if needed, 
-- or use a unique constraint that includes tournament_id (which can be NULL).

ALTER TABLE predictions ADD CONSTRAINT predictions_user_id_category_number_using_ticket_tournament_key 
UNIQUE(user_id, category, number, using_ticket, tournament_id);

-- Index for performance
CREATE INDEX IF NOT EXISTS idx_predictions_tournament_id ON predictions(tournament_id);
