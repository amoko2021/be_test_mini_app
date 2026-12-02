---
trigger: model_decision
description: "Use when writing SQL queries, modifying repositories, changing database schema/migrations, or working with transactions and time windows."
---

# Rule: Database & Repositories

## Connection Pool & Query Patterns
- Uses `asyncpg` raw SQL with connection pooling (`min_size=5`, `max_size=20`, `ssl="require"`, `server_settings={"timezone": "Asia/Ho_Chi_Minh"}` in `app/core/database.py`). No ORM is used.
- Always use parameterized queries (`$1`, `$2`, ...) via `BaseRepository` methods (`fetch_one`, `fetch_all`, `fetch_value`, `execute`, `execute_many`). Never interpolate user input into SQL strings.
- Use `async with conn.transaction():` for multi-step atomic writes (see `WithdrawalRepository.create_with_balance_deduction`).

## Schema Management Split (Critical)
- **`Database._create_tables()` (`app/core/database.py`)** runs on startup and creates: `users`, `invites`, `verify`, `minigame`, `xsmb_result`, `user_activity`, `withdraw_requests`, `logs`, `transactions`.
- **`migrations/*.sql`** defines `predictions` and `tournaments` tables (plus alterations to `users` and `predictions`). These migrations (`002` through `010`) are **not** automatically executed by `Database._create_tables()`. Ensure migrations are applied when provisioning a fresh database.
- `users` has both `id SERIAL PRIMARY KEY` and `user_id BIGINT UNIQUE` (Telegram user ID). All foreign keys and repository queries reference `user_id` (Telegram ID), not `id`.

## Domain-Specific DB Rules
- **Daily Prediction Window (`PredictionRepository._get_today_window`)**:
  - Uses `Asia/Ho_Chi_Minh` timezone.
  - Window runs from `19:00` yesterday to `18:00` today (or `19:00` today to `18:00` tomorrow if `now.hour >= 19`).
  - Daily predictions have `tournament_id IS NULL` and `using_ticket = FALSE` (hourly tournaments and ticket predictions are disabled).
  - Creating/deleting predictions is blocked during the `18:00`–`18:59` VN cutoff window (`PredictionService._is_cutoff_closed`).
- **User Auto-Creation**:
  - `UserRepository.add_balance`, `add_coins`, `update_wallet`, `add_ticket`, `set_ticket`, and `UserService.get_user_info` call `create(user_id)` (`ON CONFLICT (user_id) DO NOTHING`) before updating, so operations on new `user_id`s succeed automatically.
- **Bank Info Storage**:
  - Stored in `users.wallet` and `withdraw_requests.bank_info` as a single formatted string: `"{account_name} - {account_number} - {bank_name}"` and parsed by `UserService._parse_bank_info`.
