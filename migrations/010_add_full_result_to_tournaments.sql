-- Migration: Add full_result column to tournaments
-- Description: Store full XSMB-like results for tournaments

ALTER TABLE tournaments ADD COLUMN IF NOT EXISTS full_result JSONB;
