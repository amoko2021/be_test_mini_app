# AGENTS.md - Agentic Coding Guidelines

## Project Overview
Python async web API for a Telegram Mini App backend.
**Stack**: FastAPI, asyncpg (PostgreSQL), Pydantic v2, pytest, ruff, httpx.
**Architecture**: Clean Architecture (Controller -> Service -> Repository).

## Project Structure
- `app/api/`: FastAPI route handlers (Controllers).
- `app/bot/`: Telegram bot logic (Custom implementation via httpx).
- `app/core/`: Infrastructure (DB, security, middleware, exceptions).
- `app/repositories/`: Direct DB access (Raw SQL queries).
- `app/schemas/`: Pydantic models (Request/Response DTOs).
- `app/services/`: Business logic (Transactions, Validations).
- `app/tests/`: Pytest suite.
- `app/main.py`: Application entry point.

## Development Commands

### 1. Setup & Run
```bash
# Install dependencies
pip install -r requirements.txt

# Run server (hot reload)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 2. Testing (CRITICAL)
Run tests BEFORE and AFTER every change.
```bash
# Run all tests
pytest app/tests/ -v

# Run specific test file
pytest app/tests/test_users.py -v

# Run single test case (Best for TDD/Debugging)
pytest app/tests/test_users.py::TestUserService::test_get_user_info_success -v

# Run with coverage
pytest app/tests/ --cov=app
```

### 3. Linting & Formatting
Keep code clean.
```bash
# Check for linting errors (and auto-fix)
ruff check app/ --fix

# Format code
ruff format app/
```

## Code Standards

### Imports
Group: Stdlib -> Third-party -> Local.
```python
from typing import Optional, List
from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.services.user_service import UserService
from app.core.exceptions import NotFoundError
```

### Naming & Typing
- **Variables/Functions**: `snake_case`
- **Classes**: `PascalCase`
- **Constants**: `SCREAMING_SNAKE_CASE`
- **Type Hints**: MANDATORY for all arguments and return values.
  ```python
  async def get_balance(self, user_id: int) -> float: ...
  ```

### Architecture Patterns
1. **Repository**: Raw SQL only. No business logic.
   - Use `asyncpg` with parameterized queries (`$1`, `$2`) ALWAYS.
   - Return `dict` or `None`.
   ```python
   await self.fetch_one("SELECT * FROM users WHERE id=$1", user_id)
   ```
2. **Service**: Business logic.
   - Calls Repositories.
   - Returns dicts or Pydantic models.
   - Handles exceptions.
3. **API**: Controller layer.
   - Validates input (Pydantic).
   - Calls Service.
   - Returns `APIResponse`.

### Error Handling
Use `app.core.exceptions` instead of generic HTTPExceptions.
```python
from app.core.exceptions import NotFoundError, ValidationError

if not user:
    raise NotFoundError("User not found")
```

### Database
- Use `asyncpg` connection pool.
- Use transactions for multi-step operations.
```python
async with self.pool.acquire() as conn:
    async with conn.transaction():
        await conn.execute(...)
```

## Agent Guidelines

1. **Discovery First**:
   - Before writing code, explore `app/schemas` and `app/repositories` to understand existing data structures.
   - Check `app/core/exceptions.py` for available error types.

2. **Incremental Changes**:
   - Make small, testable changes.
   - Run `pytest` after each logical step.

3. **Safety**:
   - Never skip `ruff check`.
   - Ensure all SQL queries are parameterized to prevent injection.

4. **Testing**:
   - If fixing a bug, create a reproduction test case first.
   - If a test fails, fix the code, not the test (unless the test is demonstrably wrong).
   - Mock external services (Telegram, DB) in unit tests.

5. **No Broken Windows**:
   - Ensure the codebase is cleaner than you found it.
   - Fix linting errors immediately.

6. **Telegram Integration**:
   - Use `TelegramService` in `app/services/telegram_service.py` for sending messages.
   - Do not introduce new Telegram libraries (like aiogram) unless explicitly requested.
