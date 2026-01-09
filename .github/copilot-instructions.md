# GitHub Copilot Instructions - Telegram Mini App Backend

## Architecture Overview

This is a **Vietnamese lottery/mini-game Telegram bot backend** using aiohttp + asyncpg. Two-file monolith:
- `main.py` (920 lines): 15 API endpoints, route handlers, business logic, Telegram integration
- `database.py` (670 lines): Direct asyncpg operations, schema management, 9 tables

**Key Data Flow**: Telegram WebApp → `/validate` (HMAC-SHA256 auth) → Protected endpoints → PostgreSQL → Telegram notifications

## Critical Conventions

### Database Patterns
- **Global instance**: `from database import db` - singleton pattern, initialized in `main.py` startup
- **Railway-specific**: SSL required, `postgres://` → `postgresql://` URL conversion in `Database.__init__`
- **Timezone**: All timestamps use `Asia/Ho_Chi_Minh` (pytz), stored in `minigame` table
- **String parsing**: Bank accounts stored as `"Name - AccountNumber - BankName"` format (see `parse_bank_info()`)

### Authentication Flow
```python
# Telegram WebApp validation (main.py:23-88)
validate_init_data(init_data, BOT_TOKEN, max_age=86400)
# Uses HMAC-SHA256 with "WebAppData" secret key
# Validates hash + auth_date expiry
```
- **Decorator**: `@require_auth` extracts initData from `Authorization: tma <data>` header or POST body
- **User context**: Sets `request["user_id"]` and `request["user_data"]` for handlers

### Business Logic Patterns

**Referral System** (one-time reward):
```python
# In create_prediction(): Check if user's first prediction
invite = await db.get_invite(user_id)
if invite and not invite["rewarded"]:
    await db.add_balance(inviter_id, 1000)  # 1000 VNĐ reward
    await db.mark_invite_rewarded(user_id)
```

**Daily Prediction Constraint**:
- Enforced by unique index: `unique_guess_per_day ON minigame(user_id, DATE(time_guess))`
- `guess_number`: 2-digit number (00-99) for "số đề"
- `guess_number_loto`: Additional nullable field for "số lô tô"

**Payment Webhook** (`/postback`):
- MD5 hash validation: `hashlib.md5(f"{trans_id}-{APP_SECURE_HASH}".encode()).hexdigest()`
- Status=1: Add balance, Status=2: Reverse transaction
- Types: `complete` (survey done), `out` (screenout), `bonus` (rating)

### API Response Patterns
```python
# Success
return web.json_response({"ok": True, "data": {...}})

# Error (with status code)
return web.json_response({"ok": False, "error": "message"}, status=400)
```

### Telegram Integration
- **Rate limiting**: `SEND_SEM = asyncio.Semaphore(25)` + 0.04s sleep per message
- **Notifications**: Send on balance updates, referral rewards (see `send_telegram_message()`)
- **Channel**: `SUB_CHANNEL_ID` for broadcast messages

## Development Workflows

### Local Setup
```bash
# Environment variables required
export BOT_TOKEN="<telegram_bot_token>"
export DATABASE_URL="postgresql://user:pass@host/db"
export SUB_CHANNEL_ID="-1001783558982"

# Install & run
pip install -r requirements.txt
python main.py  # Runs on port 8000
```

### Database Schema Changes
- Tables auto-created in `database.py:create_tables()` on startup
- Manual migrations needed - no Alembic yet
- **Critical**: Always use `IF NOT EXISTS` and `DROP NOT NULL` patterns for backward compatibility

### Testing External APIs
```bash
# Validate Telegram initData
curl -X POST http://localhost:8000/validate \
  -H "Content-Type: application/json" \
  -d '{"initData": "<telegram_init_data>"}'

# Test postback webhook (survey platform)
curl "http://localhost:8000/postback?trans_id=123&user_id=456&amount_local=5.00&status=1&type=complete&secure_hash=<md5_hash>"
```

## Code Modification Rules

### When Adding Endpoints
1. Add route in `create_app()` function at bottom of `main.py`
2. Use `@require_auth` if needs user authentication
3. Extract user_id: `user_id = int(request.match_info["userId"])` (path) or `request["user_id"]` (from auth)
4. Validate with try/except for `ValueError`, return 400 for invalid input
5. Return consistent `{"ok": bool, ...}` format

### When Modifying Database
1. Add methods to `Database` class in `database.py`
2. Use parameterized queries: `await conn.fetchrow("SELECT * FROM users WHERE user_id = $1", user_id)`
3. For transactions: `async with self.pool.acquire() as conn: async with conn.transaction():`
4. Balance operations: Use `add_balance()` and `subtract_balance()` - they handle user creation

### Print Statements
- Most are commented out (debug logs) - uncomment during development
- Pattern: `# print(f"🔍 Debug message")` with emoji prefixes
- Production: All prints should be commented

## Common Pitfalls

❌ **Don't** use raw SQL string interpolation - use `$1, $2` parameters
❌ **Don't** forget timezone conversion - use `pytz.timezone("Asia/Ho_Chi_Minh")`
❌ **Don't** modify balance without `add_balance()`/`subtract_balance()` - they auto-create users
❌ **Don't** assume user exists - check `if not user_data: return 404`
❌ **Don't** use `print()` in production code - comment it out

✅ **Do** use `async with self.pool.acquire()` for DB operations
✅ **Do** validate input types before database queries
✅ **Do** use `web.json_response()` with proper status codes
✅ **Do** handle `asyncpg.UniqueViolationError` for duplicate entries (e.g., daily predictions)

## File References

- Auth logic: `main.py:23-88` (`validate_init_data`)
- Route handlers: `main.py:170-800`
- Database operations: `database.py:120-773`
- Schema definitions: `database.py:32-119`
- Telegram helpers: `main.py:450-490`
- Payment webhook: `main.py:800-1000`

## Future Architecture (See REFACTORING_PLAN.md)
Planned migration to layered architecture with services, repositories, caching, and testing. When implementing new features, consider writing them in the new structure under `src/` to facilitate gradual migration.
