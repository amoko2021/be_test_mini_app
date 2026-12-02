"""
Database connection management with asyncpg.
Provides connection pool lifecycle management.
"""

import asyncpg
from typing import Optional

from app.config import Settings


class Database:
    """Database connection pool manager."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.pool: Optional[asyncpg.Pool] = None

    async def connect(self) -> None:
        """Create the database connection pool."""
        print("Connecting to database...")
        self.pool = await asyncpg.create_pool(
            dsn=self.settings.database_url_async,
            ssl="require",
            timeout=10,
            min_size=5,
            max_size=20,
            server_settings={"timezone": "Asia/Ho_Chi_Minh"},
        )
        print("Connected to PostgreSQL!")
        await self._create_tables()

    async def disconnect(self) -> None:
        """Close the database connection pool."""
        if self.pool:
            await self.pool.close()
            print("Database connection closed.")

    async def _create_tables(self) -> None:
        """Create database tables if they don't exist."""
        async with self.pool.acquire() as conn:
            # Users table
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id SERIAL PRIMARY KEY,
                    user_id BIGINT UNIQUE,
                    balance FLOAT DEFAULT 0,
                    coins FLOAT DEFAULT 0,
                    wallet TEXT DEFAULT '',
                    language TEXT DEFAULT 'vi',
                    ticket INTEGER DEFAULT 0,
                    join_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)

            # Ensure id column exists for existing tables
            await conn.execute("""
                DO $$
                BEGIN
                    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='users' AND column_name='id') THEN
                        -- Drop the old primary key constraint. 
                        -- If other tables have foreign keys pointing to user_id, we use CASCADE.
                        ALTER TABLE users DROP CONSTRAINT IF EXISTS users_pkey CASCADE;
                        
                        -- Add the new SERIAL id column
                        ALTER TABLE users ADD COLUMN id SERIAL PRIMARY KEY;
                        
                        -- Re-add the UNIQUE constraint on user_id so it can still be used as a target for foreign keys
                        IF NOT EXISTS (SELECT 1 FROM information_schema.table_constraints WHERE table_name='users' AND constraint_type='UNIQUE' AND constraint_name='users_user_id_key') THEN
                            ALTER TABLE users ADD CONSTRAINT users_user_id_key UNIQUE (user_id);
                        END IF;
                    END IF;

                    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='users' AND column_name='coins') THEN
                        ALTER TABLE users ADD COLUMN coins FLOAT DEFAULT 0;
                    END IF;
                END $$;
            """)

            # Invites table
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS invites (
                    id SERIAL PRIMARY KEY,
                    invited_user_id BIGINT UNIQUE NOT NULL,
                    inviter_user_id BIGINT NOT NULL,
                    rewarded BOOLEAN DEFAULT FALSE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)

            # Verify table
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS verify (
                    user_id BIGINT PRIMARY KEY,
                    verified BOOLEAN DEFAULT FALSE,
                    pending_token TEXT
                );
            """)

            # Minigame table
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS minigame (
                    id SERIAL PRIMARY KEY,
                    user_id BIGINT NOT NULL,
                    guess_number CHAR(2),
                    guess_number_loto CHAR(2),
                    time_guess TIMESTAMP NOT NULL
                );
            """)

            await conn.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS unique_guess_per_day
                ON minigame (
                    user_id,
                    DATE(time_guess)
                );
            """)

            # XSMB Result table
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS xsmb_result (
                    result_date DATE PRIMARY KEY,
                    win_number TEXT NOT NULL,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                );
            """)

            # User Activity table
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS user_activity (
                    user_id BIGINT,
                    active_date DATE,
                    PRIMARY KEY (user_id, active_date)
                );
            """)

            # Withdraw Requests table
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS withdraw_requests (
                    id SERIAL PRIMARY KEY,
                    user_id BIGINT NOT NULL,
                    amount NUMERIC(15,2) NOT NULL,
                    status VARCHAR(20) DEFAULT 'pending',
                    bank_info TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP
                );
            """)

            # Logs table
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS logs (
                    id SERIAL PRIMARY KEY,
                    level VARCHAR(20) NOT NULL,
                    message TEXT NOT NULL,
                    error_name TEXT,
                    error_message TEXT,
                    error_stack TEXT,
                    error_code TEXT,
                    error_config JSONB,
                    error_response JSONB,
                    context JSONB,
                    user_info JSONB,
                    device_info JSONB,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                );
            """)

            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_logs_level ON logs(level);
                CREATE INDEX IF NOT EXISTS idx_logs_created_at ON logs(created_at DESC);
            """)

            # Transactions table
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS transactions (
                    trans_id TEXT PRIMARY KEY,
                    user_id BIGINT NOT NULL,
                    amount NUMERIC(15,2) NOT NULL,
                    amount_usd NUMERIC(15,2),
                    status SMALLINT NOT NULL,
                    type TEXT,
                    created_at TIMESTAMPTZ DEFAULT NOW(),
                    updated_at TIMESTAMPTZ DEFAULT NOW()
                );
            """)

            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_transactions_user_id ON transactions(user_id);
                CREATE INDEX IF NOT EXISTS idx_transactions_created_at ON transactions(created_at DESC);
            """)

            # Predictions table (daily XSMB)
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS predictions (
                    id SERIAL PRIMARY KEY,
                    user_id BIGINT NOT NULL,
                    category VARCHAR(20) NOT NULL,
                    number VARCHAR(10) NOT NULL,
                    using_ticket BOOLEAN DEFAULT FALSE,
                    tournament_id INTEGER,
                    created_at TIMESTAMPTZ DEFAULT NOW(),
                    updated_at TIMESTAMPTZ DEFAULT NOW()
                );
            """)

            await conn.execute("""
                ALTER TABLE predictions ADD COLUMN IF NOT EXISTS using_ticket BOOLEAN DEFAULT FALSE;
                ALTER TABLE predictions ADD COLUMN IF NOT EXISTS tournament_id INTEGER;
                CREATE INDEX IF NOT EXISTS idx_predictions_user_category ON predictions(user_id, category);
                CREATE INDEX IF NOT EXISTS idx_predictions_created_at ON predictions(created_at DESC);
            """)

            # Idempotent cleanup of disabled tournament & ticket data
            await conn.execute("""
                DELETE FROM predictions WHERE tournament_id IS NOT NULL;
                DELETE FROM predictions WHERE using_ticket = TRUE;
                ALTER TABLE predictions DROP CONSTRAINT IF EXISTS predictions_tournament_id_fkey;
                DROP INDEX IF EXISTS idx_predictions_tournament_id;
                DROP TABLE IF EXISTS tournaments CASCADE;
                UPDATE users SET ticket = 0 WHERE ticket IS DISTINCT FROM 0;
            """)

        print("Database tables initialized.")


# Global database instance (will be initialized in main.py)
db: Optional[Database] = None


async def get_database() -> Database:
    """Get the database instance."""
    if db is None:
        raise RuntimeError("Database not initialized")
    return db


async def get_pool() -> asyncpg.Pool:
    """Get the database connection pool."""
    if db is None or db.pool is None:
        raise RuntimeError("Database not initialized")
    return db.pool
