import asyncpg
from typing import Optional, Tuple
import os
from cache import cache


class Database:
    def __init__(self):
        url = os.getenv("DATABASE_URL")

        # Fix Railway: convert postgres:// → postgresql://
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql://", 1)

        # Fix lỗi xuống dòng
        self.DATABASE_URL = url.strip()

        self.pool = None

    async def init(self):
        print("Database Connection")
        print("Attempting to connect to the database...")

        # 🔥 BẮT BUỘC CHO RAILWAY → SSL REQUIRE
        # Optimized pool settings for high concurrency
        self.pool = await asyncpg.create_pool(
            dsn=self.DATABASE_URL,
            ssl="require",
            min_size=10,  # Minimum connections
            max_size=50,  # Maximum connections for high load
            timeout=10,  # Connection timeout
            command_timeout=30,  # Query timeout
            max_queries=50000,  # Queries per connection before recycling
            max_inactive_connection_lifetime=300,  # Recycle idle connections
        )

        print("Connected to PostgreSQL!")
        await self.create_tables()

    async def create_tables(self):
        async with self.pool.acquire() as conn:
            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id BIGINT PRIMARY KEY,
                    balance FLOAT DEFAULT 0,
                    wallet TEXT DEFAULT '',
                    join_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """
            )

            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS invites (
                    id SERIAL PRIMARY KEY,
                    invited_user_id BIGINT UNIQUE NOT NULL,
                    inviter_user_id BIGINT NOT NULL,
                    rewarded BOOLEAN DEFAULT FALSE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """
            )

            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS verify ( 
                    user_id BIGINT PRIMARY KEY, 
                    verified BOOLEAN DEFAULT FALSE, 
                    pending_token TEXT 
                    );
            """
            )

            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS minigame (
                    id SERIAL PRIMARY KEY,
                    user_id BIGINT NOT NULL,
                    guess_number CHAR(2),
                    time_guess TIMESTAMP NOT NULL
                );
                """
            )

            await conn.execute(
                """
            CREATE UNIQUE INDEX IF NOT EXISTS unique_guess_per_day
            ON minigame (
                user_id,
                DATE(time_guess AT TIME ZONE 'Asia/Ho_Chi_Minh')
            );
            """
            )

            # Drop NOT NULL constraint from guess_number if it exists
            await conn.execute(
                """
                ALTER TABLE minigame ALTER COLUMN guess_number DROP NOT NULL;
                """
            )

            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS xsmb_result (
                    result_date DATE PRIMARY KEY,
                    win_number TEXT NOT NULL,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                );
            """
            )

            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS user_activity (
                user_id BIGINT,
                active_date DATE,
                PRIMARY KEY (user_id, active_date)
            );
            """
            )

            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS withdraw_requests (
                id SERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL,
                amount NUMERIC(15,2) NOT NULL,
                status VARCHAR(20) DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP
            );
            """
            )

            # Add language column to users table if it doesn't exist
            await conn.execute(
                """
                ALTER TABLE users ADD COLUMN IF NOT EXISTS language TEXT DEFAULT 'vi';
                """
            )

            # Add bank_info column to withdraw_requests table if it doesn't exist
            await conn.execute(
                """
                ALTER TABLE withdraw_requests ADD COLUMN IF NOT EXISTS bank_info TEXT;
                """
            )

            # Add updated_at column to withdraw_requests table if it doesn't exist
            await conn.execute(
                """
                ALTER TABLE withdraw_requests ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP;
                """
            )

            # Add guess_number_loto column to minigame table if it doesn't exist
            await conn.execute(
                """
                ALTER TABLE minigame ADD COLUMN IF NOT EXISTS guess_number_loto CHAR(2);
                """
            )

            # Create logs table
            await conn.execute(
                """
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
                """
            )

            # Create index for faster queries
            await conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_logs_level ON logs(level);
                CREATE INDEX IF NOT EXISTS idx_logs_created_at ON logs(created_at DESC);
                """
            )

            # Create transactions table for survey postbacks
            await conn.execute(
                """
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
                """
            )

            # Create index for faster queries
            await conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_transactions_user_id ON transactions(user_id);
                CREATE INDEX IF NOT EXISTS idx_transactions_created_at ON transactions(created_at DESC);
                """
            )

            # Additional performance indexes
            await conn.execute(
                """
                -- Index for faster user lookups
                CREATE INDEX IF NOT EXISTS idx_users_balance ON users(balance DESC);
                
                -- Index for faster withdraw queries
                CREATE INDEX IF NOT EXISTS idx_withdraw_user_status ON withdraw_requests(user_id, status);
                CREATE INDEX IF NOT EXISTS idx_withdraw_created ON withdraw_requests(created_at DESC);
                
                -- Index for faster minigame queries
                CREATE INDEX IF NOT EXISTS idx_minigame_user_time ON minigame(user_id, time_guess DESC);
                CREATE INDEX IF NOT EXISTS idx_minigame_date ON minigame((time_guess AT TIME ZONE 'Asia/Ho_Chi_Minh')::date);
                
                -- Index for faster invite queries
                CREATE INDEX IF NOT EXISTS idx_invites_inviter ON invites(inviter_user_id, created_at DESC);
                CREATE INDEX IF NOT EXISTS idx_invites_rewarded ON invites(rewarded) WHERE rewarded = FALSE;
                
                -- Index for user activity
                CREATE INDEX IF NOT EXISTS idx_user_activity_date ON user_activity(active_date DESC);
                
                -- Index for transaction lookups
                CREATE INDEX IF NOT EXISTS idx_transactions_user_status ON transactions(user_id, status);
                """
            )

        print("Tables checked & created successfully!")

    async def check_user_exist(self, user_id: int) -> bool:
        """Check if user exists in database"""
        async with self.pool.acquire() as conn:
            result = await conn.fetchval(
                "SELECT user_id FROM users WHERE user_id = $1", user_id
            )
        return result is not None

    async def get_user_data(self, user_id: int) -> Optional[dict]:
        """Retrieve user data as a dictionary with caching"""
        # Try cache first
        cache_key = f"user:{user_id}"
        cached = await cache.get(cache_key)
        if cached:
            return cached

        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT user_id, balance, wallet, join_at, language FROM users WHERE user_id = $1",
                user_id,
            )
        if row:
            data = {
                "user_id": row["user_id"],
                "balance": row["balance"],
                "wallet": row["wallet"],
                "join_date": row["join_at"].strftime("%Y-%m-%d"),
                "language": row["language"],
            }
            # Cache for 2 minutes
            await cache.set(cache_key, data, ttl=120)
            return data
        return None

    async def update_user_language(self, user_id: int, language: str) -> None:
        """Update user's language preference"""
        async with self.pool.acquire() as conn:
            await conn.execute(
                "UPDATE users SET language = $1 WHERE user_id = $2", language, user_id
            )

    async def get_total_users(self) -> int:
        async with self.pool.acquire() as conn:
            return await conn.fetchval("SELECT COUNT(*) FROM users")

    async def add_user(
        self, user_id: int, balance: float = 0, wallet: str = ""
    ) -> None:
        """Insert a new user with optional balance and wallet. If user exists, do nothing."""
        async with self.pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO users (user_id, balance, wallet)
                VALUES ($1, $2, $3)
                ON CONFLICT (user_id) DO NOTHING
                """,
                user_id,
                balance,
                wallet,
            )

    async def get_all_user_ids(self):
        async with self.pool.acquire() as conn:
            rows = await conn.fetch("SELECT user_id FROM users")
            return [row["user_id"] for row in rows]

    async def add_balance(self, user_id: int, amount: float) -> None:
        """Add balance to user account"""
        # Ensure user exists (creates if missing)
        await self.add_user(user_id)
        async with self.pool.acquire() as conn:
            await conn.execute(
                """UPDATE users SET balance = balance + $1 WHERE user_id = $2""",
                amount,
                user_id,
            )
        # Invalidate cache
        await cache.delete(f"user:{user_id}")

    async def subtract_balance(self, user_id: int, amount: float) -> None:
        """Subtract balance from user account (for transaction reversals)"""
        async with self.pool.acquire() as conn:
            await conn.execute(
                """UPDATE users SET balance = balance - $1 WHERE user_id = $2""",
                amount,
                user_id,
            )

    async def store_transaction(
        self,
        trans_id: str,
        user_id: int,
        amount: float,
        amount_usd: float,
        status: int,
        trans_type: str,
    ) -> None:
        """Store or update a transaction"""
        async with self.pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO transactions (trans_id, user_id, amount, amount_usd, status, type, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6, NOW())
                ON CONFLICT (trans_id) 
                DO UPDATE SET 
                    status = EXCLUDED.status,
                    updated_at = NOW()
                """,
                trans_id,
                user_id,
                amount,
                amount_usd,
                status,
                trans_type,
            )

    async def get_transaction(self, trans_id: str) -> Optional[dict]:
        """Get transaction by trans_id"""
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                """SELECT trans_id, user_id, amount, amount_usd, status, type, created_at, updated_at 
                   FROM transactions WHERE trans_id = $1""",
                trans_id,
            )
        if row:
            return {
                "trans_id": row["trans_id"],
                "user_id": row["user_id"],
                "amount": float(row["amount"]),
                "amount_usd": float(row["amount_usd"]) if row["amount_usd"] else None,
                "status": row["status"],
                "type": row["type"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }
        return None

    async def update_wallet(self, user_id: int, wallet_value: str) -> None:
        """Set user's wallet string. Creates user if missing."""
        # Ensure user exists (creates if missing) and set provided wallet
        await self.add_user(user_id)
        async with self.pool.acquire() as conn:
            await conn.execute(
                """UPDATE users SET wallet = $1 WHERE user_id = $2""",
                wallet_value,
                user_id,
            )
        # Invalidate cache
        await cache.delete(f"user:{user_id}")

    async def create_user_if_not_exists(self, user_id: int):
        async with self.pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO verify (user_id)
                VALUES ($1)
                ON CONFLICT (user_id) DO NOTHING
            """,
                user_id,
            )

    async def set_pending_token(self, user_id: int, token: str):
        async with self.pool.acquire() as conn:
            await conn.execute(
                """
                UPDATE verify
                SET pending_token=$2
                WHERE user_id=$1
            """,
                user_id,
                token,
            )

    async def get_pending_token(self, user_id: int):
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT pending_token FROM verify WHERE user_id=$1
            """,
                user_id,
            )
            return row["pending_token"] if row else None

    async def set_verified(self, user_id: int):
        async with self.pool.acquire() as conn:
            await conn.execute(
                """
                UPDATE verify
                SET verified=TRUE, pending_token=NULL
                WHERE user_id=$1
            """,
                user_id,
            )

    async def is_verified(self, user_id: int) -> bool:
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT verified FROM verify WHERE user_id=$1
            """,
                user_id,
            )
            return row["verified"] if row else False

    async def insert_minigame(self, user_id: int, guess_number: str, time_guess):
        """Insert or update guess_number for today. If record exists, update it."""
        async with self.pool.acquire() as conn:
            # Try to update first
            result = await conn.execute(
                """
                UPDATE minigame
                SET guess_number = $1
                WHERE user_id = $2
                AND (time_guess AT TIME ZONE 'Asia/Ho_Chi_Minh')::date =
                    (NOW() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
                """,
                guess_number,
                user_id,
            )

            # If no rows updated, insert new record
            if result == "UPDATE 0":
                await conn.execute(
                    """
                    INSERT INTO minigame (user_id, guess_number, time_guess)
                    VALUES ($1, $2, $3)
                    """,
                    user_id,
                    guess_number,
                    time_guess,
                )

    async def get_today_guess(self, user_id: int):
        # Try cache first
        cache_key = f"guess:today:{user_id}"
        cached = await cache.get(cache_key)
        if cached:
            return cached

        row = await self.pool.fetchrow(
            """
            SELECT guess_number, guess_number_loto
            FROM minigame
            WHERE user_id = $1
            AND (time_guess AT TIME ZONE 'Asia/Ho_Chi_Minh')::date =
                (NOW() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
            LIMIT 1
            """,
            user_id,
        )

        if row:
            data = dict(row)
            # Cache for 5 minutes
            await cache.set(cache_key, data, ttl=300)
            return data
        return row

    async def update_guess_number_loto(
        self, user_id: int, guess_number_loto: str, time_guess
    ) -> dict:
        """
        Cập nhật guess_number_loto cho user hôm nay.
        Nếu chưa có record thì tạo mới.
        Return {"success": True, "message": ...}
        """
        async with self.pool.acquire() as conn:
            # Try update first
            result = await conn.execute(
                """
                UPDATE minigame
                SET guess_number_loto = $1
                WHERE user_id = $2
                AND (time_guess AT TIME ZONE 'Asia/Ho_Chi_Minh')::date =
                    (NOW() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
                """,
                guess_number_loto,
                user_id,
            )

            # If no rows updated, insert new record
            if result == "UPDATE 0":
                await conn.execute(
                    """
                    INSERT INTO minigame (user_id, guess_number_loto, time_guess)
                    VALUES ($1, $2, $3)
                    """,
                    user_id,
                    guess_number_loto,
                    time_guess,
                )
                return {
                    "success": True,
                    "message": "Loto prediction created successfully",
                }
            return {
                "success": True,
                "message": "Loto prediction updated successfully",
            }

    async def mark_user_active_today(self, user_id: int):
        async with self.pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO user_activity (user_id, active_date)
                VALUES (
                    $1,
                    (NOW() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
                )
                ON CONFLICT (user_id, active_date) DO NOTHING
                """,
                user_id,
            )

    async def get_today_active_users(self) -> int:
        async with self.pool.acquire() as conn:
            return await conn.fetchval(
                """
                SELECT COUNT(*)
                FROM user_activity
                WHERE active_date = (NOW() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
                """
            )

    # Lấy active theo ngày bất kỳ
    async def get_active_users_by_date(self, date_str: str) -> int:
        async with self.pool.acquire() as conn:
            return await conn.fetchval(
                """
                SELECT COUNT(*)
                FROM user_activity
                WHERE active_date = $1::date
                """,
                date_str,
            )

    async def add_invite_if_not_exists(self, uid, inviter_id):
        async with self.pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO invites (invited_user_id, inviter_user_id)
                VALUES ($1, $2)
                ON CONFLICT (invited_user_id) DO NOTHING
            """,
                uid,
                inviter_id,
            )

    async def get_invited_users(self, inviter_user_id: int):
        """
        Lấy danh sách người được mời bởi user.
        Trả về danh sách các user đã được mời, sắp xếp từ mới nhất.
        """
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT id, invited_user_id, inviter_user_id, rewarded, created_at
                FROM invites
                WHERE inviter_user_id = $1
                ORDER BY created_at DESC
                """,
                inviter_user_id,
            )

            result = []
            for row in rows:
                result.append(
                    {
                        "id": row["id"],
                        "invited_user_id": row["invited_user_id"],
                        "inviter_user_id": row["inviter_user_id"],
                        "rewarded": row["rewarded"],
                        "created_at": row["created_at"].strftime("%Y-%m-%d %H:%M:%S"),
                    }
                )

            return result

    async def mark_withdraw_as_paid(self, withdraw_id: int) -> bool:
        """
        Đánh dấu yêu cầu rút tiền là đã thanh toán.
        Chỉ update khi trạng thái đang là 'pending'.

        return True  -> update thành công
            False -> không tồn tại / đã xử lý trước đó
        """
        async with self.pool.acquire() as conn:
            result = await conn.execute(
                """
                UPDATE withdraw_requests
                SET status = 'paid'
                WHERE id = $1
                AND status = 'pending'
                """,
                withdraw_id,
            )

        # asyncpg trả về: 'UPDATE 1' hoặc 'UPDATE 0'
        return result.endswith("1")

    async def mark_withdraw_as_canceled(self, withdraw_id: int) -> bool:
        """
        Đánh dấu yêu cầu rút tiền là đã hủy.
        Chỉ hủy khi trạng thái đang là 'pending'.

        return True  -> hủy thành công
            False -> không tồn tại / đã xử lý trước đó
        """
        async with self.pool.acquire() as conn:
            result = await conn.execute(
                """
                UPDATE withdraw_requests
                SET status = 'canceled'
                WHERE id = $1
                AND status = 'pending'
                """,
                withdraw_id,
            )

        # asyncpg trả về: 'UPDATE 1' hoặc 'UPDATE 0'
        return result.endswith("1")

    async def get_today_guess_users_count(self) -> int:
        query = """
            SELECT COUNT(DISTINCT user_id)
            FROM minigame
            WHERE (time_guess AT TIME ZONE 'Asia/Ho_Chi_Minh')::date =
                (NOW() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        """
        async with self.pool.acquire() as conn:
            return await conn.fetchval(query)

    async def get_withdraw_history(self, user_id: int):
        """
        Lấy lịch sử rút tiền của user.
        Trả về danh sách các yêu cầu rút tiền, sắp xếp từ mới nhất.
        """
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT id, user_id, amount, status, created_at, updated_at, bank_info
                FROM withdraw_requests
                WHERE user_id = $1
                ORDER BY created_at DESC
                """,
                user_id,
            )

            result = []
            for row in rows:
                result.append(
                    {
                        "id": row["id"],
                        "user_id": row["user_id"],
                        "amount": float(row["amount"]),
                        "status": row["status"],
                        "created_at": row["created_at"].strftime("%Y-%m-%d %H:%M:%S"),
                        "updated_at": (
                            row["updated_at"].strftime("%Y-%m-%d %H:%M:%S")
                            if row["updated_at"]
                            else None
                        ),
                        "bank_info": row["bank_info"],
                    }
                )

            return result

    async def create_withdraw_request(
        self, user_id: int, amount: float, bank_info: str = None
    ) -> dict:
        """
        Tạo yêu cầu rút tiền mới.
        Kiểm tra balance của user, nếu đủ thì trừ tiền và tạo yêu cầu.
        Return: {"success": True, "request_id": id} nếu thành công
                {"success": False, "error": message} nếu thất bại
        """
        async with self.pool.acquire() as conn:
            # Check user balance
            user_data = await conn.fetchrow(
                "SELECT balance FROM users WHERE user_id = $1", user_id
            )

            if not user_data:
                return {"success": False, "error": "User not found"}

            current_balance = float(user_data["balance"])

            if current_balance < amount:
                return {
                    "success": False,
                    "error": "Insufficient balance",
                    "current_balance": current_balance,
                    "requested_amount": amount,
                }

            # Start transaction
            async with conn.transaction():
                # Deduct balance
                await conn.execute(
                    "UPDATE users SET balance = balance - $1 WHERE user_id = $2",
                    amount,
                    user_id,
                )

                # Create withdraw request
                request_id = await conn.fetchval(
                    """
                    INSERT INTO withdraw_requests (user_id, amount, status, bank_info)
                    VALUES ($1, $2, 'pending', $3)
                    RETURNING id
                    """,
                    user_id,
                    amount,
                    bank_info,
                )

            return {
                "success": True,
                "request_id": request_id,
                "amount": amount,
                "new_balance": current_balance - amount,
            }

    async def insert_log(
        self,
        level: str,
        message: str,
        error: dict = None,
        context: dict = None,
        user_info: dict = None,
        device_info: dict = None,
    ) -> int:
        """
        Insert a log entry from frontend.
        Return: log_id
        """
        import json

        async with self.pool.acquire() as conn:
            log_id = await conn.fetchval(
                """
                INSERT INTO logs (
                    level, message, 
                    error_name, error_message, error_stack, error_code, error_config, error_response,
                    context, user_info, device_info
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                RETURNING id
                """,
                level,
                message,
                error.get("name") if error else None,
                error.get("message") if error else None,
                error.get("stack") if error else None,
                error.get("code") if error else None,
                (
                    json.dumps(error.get("config"))
                    if error and error.get("config")
                    else None
                ),
                (
                    json.dumps(error.get("response"))
                    if error and error.get("response")
                    else None
                ),
                json.dumps(context) if context else None,
                json.dumps(user_info) if user_info else None,
                json.dumps(device_info) if device_info else None,
            )

            return log_id

    async def get_invite(self, uid):
        async with self.pool.acquire() as conn:
            return await conn.fetchrow(
                """
                SELECT * FROM invites WHERE invited_user_id=$1
            """,
                uid,
            )

    async def mark_invite_rewarded(self, uid):
        async with self.pool.acquire() as conn:
            await conn.execute(
                """
                UPDATE invites SET rewarded=TRUE
                WHERE invited_user_id=$1
            """,
                uid,
            )


db = Database()
