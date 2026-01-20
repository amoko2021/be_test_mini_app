-- Migration: Add using_ticket column to predictions
-- Description: Track if a prediction was made using a ticket for higher rewards

ALTER TABLE predictions ADD COLUMN IF NOT EXISTS using_ticket BOOLEAN DEFAULT FALSE;

-- Update unique constraint to include using_ticket
-- First drop the old constraint if it exists
ALTER TABLE predictions DROP CONSTRAINT IF EXISTS predictions_user_id_category_number_key;
-- Add the new unique constraint
ALTER TABLE predictions ADD CONSTRAINT predictions_user_id_category_number_using_ticket_key UNIQUE(user_id, category, number, using_ticket);
