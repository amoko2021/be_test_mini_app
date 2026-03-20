-- Migration: Create tournaments and tournament_predictions tables
-- Description: Support hourly tournaments with free-to-play predictions and coin rewards

CREATE TABLE IF NOT EXISTS tournaments (
    id SERIAL PRIMARY KEY,
    start_time TIMESTAMP WITH TIME ZONE NOT NULL,
    end_time TIMESTAMP WITH TIME ZONE NOT NULL,
    result VARCHAR(10), -- The winning number (e.g., "42")
    status VARCHAR(20) NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'closed', 'processing')),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS tournament_predictions (
    id SERIAL PRIMARY KEY,
    tournament_id INTEGER NOT NULL REFERENCES tournaments(id) ON DELETE CASCADE,
    user_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    guess_number VARCHAR(10) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(tournament_id, user_id) -- One prediction per user per tournament
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_tournaments_status ON tournaments(status);
CREATE INDEX IF NOT EXISTS idx_tournaments_end_time ON tournaments(end_time);
CREATE INDEX IF NOT EXISTS idx_tournament_predictions_tournament_id ON tournament_predictions(tournament_id);
CREATE INDEX IF NOT EXISTS idx_tournament_predictions_user_id ON tournament_predictions(user_id);

-- Update trigger for updated_at on tournaments
CREATE TRIGGER update_tournaments_updated_at BEFORE UPDATE ON tournaments
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

COMMENT ON TABLE tournaments IS 'Hourly tournaments for predictions';
COMMENT ON TABLE tournament_predictions IS 'User predictions for tournaments';
