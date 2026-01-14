# AGENTS.md - Agentic Coding Guidelines

## Project Overview

Python async web API for a Telegram Mini App backend with FastAPI, asyncpg, Pydantic v2, and PostgreSQL.

## Architecture

Clean Architecture with separation of concerns:
- `app/api/` - Route handlers (Controllers)
- `app/schemas/` - Pydantic models (DTOs)
- `app/services/` - Business logic
- `app/repositories/` - Data access (asyncpg)
- `app/core/` - Infrastructure (database, security, middleware)
- `app/tests/` - pytest test suite

## Commands

```bash
# Install
pip install -r requirements.txt

# Run server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Environment
BOT_TOKEN=<token> DATABASE_URL=<postgres_url> SUB_CHANNEL_ID=<id>

# Testing
pytest app/tests/ -v                                   # All tests
pytest app/tests/test_auth.py                          # Specific file
pytest app/tests/test_auth.py::test_validate_success   # Single test
pytest app/tests/ --cov=app                            # Coverage

# Linting
ruff check app/              # Check all
ruff format app/             # Format all
```

## Code Style

### Imports
1. Standard library (alphabetical)
2. Third-party
3. Local imports

```python
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.services.user_service import UserService
```

### Formatting
- 4 spaces indentation
- ~88-100 char line length
- Double quotes
- Trailing commas in multi-line dicts/lists

### Type Hints
- Use type hints for all parameters/returns
- Pydantic models for request/response
- `Optional[T]` or `T | None` for nullable

```python
async def get_user(self, user_id: int) -> Optional[dict]:
    return None
```

### Naming
- Functions/variables: `snake_case`
- Constants: `SCREAMING_SNAKE_CASE`
- Classes: `PascalCase`
- Pydantic models: `PascalCase` + suffix (e.g., `UserResponse`)

## FastAPI Patterns

### Route Handler
```python
from fastapi import APIRouter, Depends, Path

router = APIRouter(prefix="/users", tags=["users"])

@router.get("/{user_id}")
async def get_user(
    user_id: int = Path(..., gt=0),
    service: UserService = Depends(get_user_service),
) -> UserResponse:
    return await service.get_user(user_id)
```

### Dependency Injection
```python
# app/dependencies.py
def get_user_service(repo: UserRepository = Depends(get_user_repository)) -> UserService:
    return UserService(repo)
```

### Authentication
```python
from app.core.security import require_auth

@router.get("/protected")
async def protected(user_id: int = Depends(require_auth)):
    pass
```

## Error Handling

- Use `HTTPException` for HTTP errors
- Custom exceptions in `app/core/exceptions.py`
- API responses: `{"ok": True, "data": {...}}` or `{"ok": False, "error": "..."}`

```python
from fastapi import HTTPException
raise HTTPException(status_code=404, detail="Not found")
```

## Database Patterns

- Parameterized queries with `$1, $2`
- `ON CONFLICT DO NOTHING` for upserts
- Transactions for multi-step ops

```python
async with self.pool.acquire() as conn:
    async with conn.transaction():
        await conn.execute("UPDATE users SET balance = balance - $1 WHERE id = $2", amount, uid)
```

## Pydantic Schemas

```python
from pydantic import BaseModel, Field, field_validator

class WithdrawRequest(BaseModel):
    user_id: int = Field(..., gt=0)
    amount: float = Field(..., gt=0)

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, v: float) -> float:
        if v < 10000:
            raise ValueError("Minimum 10000")
        return v
```

## Adding Features

### New Endpoint
1. Create schema in `app/schemas/`
2. Add repo method in `app/repositories/` (if needed)
3. Add service method in `app/services/`
4. Create route in `app/api/`
5. Register in `app/api/router.py` (if new file)
6. Add `Depends(require_auth)` if auth needed

### Database Operations
- Add to appropriate repository
- Use `async with self.pool.acquire() as conn:`
- Parameterized queries, return typed results

### Testing
- Add test in `app/tests/`
- Mock repository layer
- Test service logic
- Run: `pytest app/tests/test_new.py -v`

## Git Commits

```
fix: description
feat: description
refactor: description
test: description
docs: description
```

## Key Tables

`users`, `invites`, `verify`, `minigame`, `withdraw_requests`, `transactions`, `logs`, `user_activity`, `xsmb_result`
