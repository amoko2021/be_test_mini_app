-- Migration: Create predictions table
-- Description: Support multiple predictions per user per category (4 categories, max 10 each)

CREATE TABLE IF NOT EXISTS predictions (
    id SERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    category VARCHAR(50) NOT NULL CHECK (category IN ('db_2', 'loto_2', 'db_3', 'loto_3')),
    number VARCHAR(3) NOT NULL CHECK (number ~ '^\d{2,3}$'),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(user_id, category, number)
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_predictions_user_category ON predictions(user_id, category);
CREATE INDEX IF NOT EXISTS idx_predictions_user_id ON predictions(user_id);
CREATE INDEX IF NOT EXISTS idx_predictions_category ON predictions(category);
CREATE INDEX IF NOT EXISTS idx_predictions_created_at ON predictions(created_at);

-- Update trigger for updated_at
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER update_predictions_updated_at BEFORE UPDATE ON predictions
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

COMMENT ON TABLE predictions IS 'User predictions for lottery games';
COMMENT ON COLUMN predictions.user_id IS 'User ID from users table';
COMMENT ON COLUMN predictions.category IS 'Prediction category: db_2 (Giải ĐB 2 số), loto_2 (Lô Tô 2 số), db_3 (Đặc Biệt 3 số), loto_3 (Lô Tô 3 số)';
COMMENT ON COLUMN predictions.number IS 'Predicted number (2 or 3 digits)';
