# AGENTS.md - Agentic Coding Guidelines

## Project Overview

This is a Python async web API for a Telegram Mini App backend. It provides:
- User authentication via Telegram WebApp initData validation
- Bank account and balance management
- Withdrawal requests processing
- Prediction/minigame features (XSMB lottery)
- Invite/referral system with rewards
- Survey postback handling with transaction tracking

**Tech Stack**: Python 3.x, aiohttp (web framework), asyncpg (PostgreSQL async driver), pytz

## Build/Lint/Test Commands

### Install Dependencies
```bash
pip install -r requirements.txt
```

### Run the Server
```bash
python main.py
```
Server runs on port 8000 by default.

### Environment Variables Required
```bash
BOT_TOKEN=<telegram_bot_token>           # Required
DATABASE_URL=<postgresql_connection_url>  # Required
SUB_CHANNEL_ID=<telegram_channel_id>      # Optional, defaults to -1001783558982
```

### Testing
No formal test framework is configured. To add tests:
```bash
pip install pytest pytest-asyncio
pytest tests/                           # Run all tests
pytest tests/test_file.py               # Run specific file
pytest tests/test_file.py::test_name    # Run single test
pytest -v                               # Verbose output
```

### Linting (Recommended Setup)
```bash
pip install ruff
ruff check .                            # Check all files
ruff check main.py                      # Check specific file
ruff format .                           # Format all files
```

## Code Style Guidelines

### File Structure
- `main.py` - HTTP routes, request handlers, authentication decorators
- `database.py` - Database class with all PostgreSQL operations
- `requirements.txt` - Python dependencies

### Import Order
1. Standard library imports (sorted alphabetically)
2. Third-party imports
3. Local imports

```python
import hashlib
import hmac
import json
import os
import time
from datetime import datetime
from urllib.parse import parse_qs

import aiohttp
import asyncio
import pytz
from aiohttp import web

from database import db
```

### Formatting
- **Indentation**: 4 spaces
- **Line length**: ~88-100 characters (no strict limit, keep readable)
- **Quotes**: Double quotes for strings
- **Trailing commas**: Use in multi-line dicts/lists

### Type Hints
- Use type hints for function parameters and return values
- Use `Optional[T]` for nullable types
- Import from `typing` module

```python
from typing import Optional

async def get_user_data(self, user_id: int) -> Optional[dict]:
    """Retrieve user data as a dictionary"""
```

### Naming Conventions
- **Functions/Methods**: `snake_case` (e.g., `get_user_data`, `create_withdraw_request`)
- **Variables**: `snake_case` (e.g., `user_id`, `bank_info`)
- **Constants**: `SCREAMING_SNAKE_CASE` (e.g., `BOT_TOKEN`, `TELEGRAM_API`)
- **Classes**: `PascalCase` (e.g., `Database`)
- **Route handlers**: Descriptive verbs (e.g., `get_bank_account`, `update_balance`)

### Async/Await Patterns
- All database operations are async
- Use `async with` for connection pool acquisition
- Use semaphores for rate limiting external APIs

```python
async with self.pool.acquire() as conn:
    result = await conn.fetchrow("SELECT ...", param)

async with SEND_SEM:  # Rate limit Telegram API
    await session.post(...)
```

### Error Handling
- Return JSON responses with `{"ok": False, "error": "message"}` for errors
- Use appropriate HTTP status codes:
  - 400: Bad request / validation errors
  - 401: Authentication errors
  - 403: Forbidden (invalid hash, etc.)
  - 404: Resource not found
  - 500: Server errors
- Catch specific exceptions before generic `Exception`

```python
try:
    user_id = int(request.match_info["userId"])
    # ... operation
except ValueError:
    return web.json_response({"ok": False, "error": "Invalid user ID"}, status=400)
except Exception as e:
    return web.json_response({"ok": False, "error": str(e)}, status=500)
```

### API Response Format
All endpoints return JSON with consistent structure:
```python
# Success
{"ok": True, "data": {...}}
{"ok": True, "message": "Operation successful", "data": {...}}

# Error
{"ok": False, "error": "Error description"}
```

### Database Patterns
- Use parameterized queries with `$1, $2, ...` placeholders
- Use `ON CONFLICT DO NOTHING` for upserts
- Use transactions for multi-step operations
- Always check if user exists before operations

```python
async with conn.transaction():
    await conn.execute("UPDATE users SET balance = balance - $1 WHERE user_id = $2", amount, user_id)
    request_id = await conn.fetchval("INSERT INTO ... RETURNING id", ...)
```

### Authentication
- Use `@require_auth` decorator for protected endpoints
- Extract initData from `Authorization: tma <initData>` header
- Validate using HMAC-SHA256 with bot token

### Docstrings
Use docstrings for functions with non-obvious behavior:
```python
async def create_withdraw_request(self, user_id: int, amount: float, bank_info: str = None) -> dict:
    """
    Create withdrawal request.
    Check balance, deduct amount, create request record.
    Return: {"success": True, "request_id": id} or {"success": False, "error": message}
    """
```

### Comments
- Use comments sparingly for complex logic
- Vietnamese comments are acceptable in this codebase
- Remove debug print statements before committing (or comment them out)

### Git Commit Convention
Use conventional commits format:
```
fix: description of bug fix
feat: description of new feature
Add: description of new addition
```

Examples from history:
- `fix: send Telegram notification for user balance above 5000`
- `Add transaction handling for postbacks with reversal support`

## Route Patterns

| Method | Path | Handler | Auth |
|--------|------|---------|------|
| POST | /validate | validate | No |
| GET | /bank-account/{userId} | get_bank_account | Yes |
| PUT | /bank-account/{userId} | update_bank_account | Yes |
| GET | /userInfo/{userId} | get_user_info | Yes |
| PUT | /balance/{userId} | update_balance | Yes |
| GET | /withdraw-history/{userId} | get_withdraw_history | Yes |
| POST | /withdraw-request | create_withdraw_request | Yes |
| POST | /prediction | create_prediction | Yes |
| POST | /prediction-loto | create_prediction_loto | Yes |
| GET | /prediction/{userId} | get_prediction | Yes |
| GET | /prediction/today/{userId} | get_prediction_today | Yes |
| GET | /invites/{userId} | get_invites | Yes |
| POST | /api/logs | receive_logs | No |
| GET | /postback | handle_postback | No (uses secure_hash) |

## Database Schema

Key tables: `users`, `invites`, `verify`, `minigame`, `withdraw_requests`, `transactions`, `logs`, `user_activity`, `xsmb_result`

## Common Patterns

### Adding a New Endpoint
1. Create handler function in `main.py`
2. Add `@require_auth` decorator if authentication needed
3. Register route in `create_app()`
4. Add OPTIONS route if CORS preflight needed

### Adding Database Operations
1. Add method to `Database` class in `database.py`
2. Use `async with self.pool.acquire() as conn:`
3. Use parameterized queries
4. Return dict with consistent structure
