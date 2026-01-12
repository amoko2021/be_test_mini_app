# AGENTS.md - Agentic Coding Guidelines

## Project Overview

This is a Python async web API for a Telegram Mini App backend. It provides:
- User authentication via Telegram WebApp initData validation
- Bank account and balance management
- Withdrawal requests processing
- Prediction/minigame features (XSMB lottery)
- Invite/referral system with rewards
- Survey postback handling with transaction tracking

**Tech Stack**: Python 3.11+, FastAPI, asyncpg (PostgreSQL async driver), Pydantic v2, uvicorn

## Architecture

The project follows **Clean Architecture** with clear separation of concerns:

```
app/
├── main.py              # FastAPI application entry point
├── config.py            # Pydantic Settings configuration
├── dependencies.py      # Dependency injection providers
├── api/                 # Route handlers (Controllers)
│   ├── router.py        # Main router aggregating all routes
│   ├── auth.py          # POST /validate
│   ├── users.py         # /bank-account, /userInfo, /balance
│   ├── withdrawals.py   # /withdraw-request, /withdraw-history
│   ├── predictions.py   # /prediction, /prediction-loto
│   ├── invites.py       # /invites
│   ├── postback.py      # /postback
│   └── logs.py          # /api/logs
├── schemas/             # Pydantic models (DTOs)
│   ├── common.py        # Base response schemas
│   ├── auth.py          # Auth request/response
│   ├── user.py          # User schemas
│   ├── withdrawal.py    # Withdrawal schemas
│   ├── prediction.py    # Prediction schemas
│   ├── invite.py        # Invite schemas
│   ├── postback.py      # Postback schemas
│   └── log.py           # Log schemas
├── services/            # Business logic layer
│   ├── auth_service.py
│   ├── user_service.py
│   ├── withdrawal_service.py
│   ├── prediction_service.py
│   ├── invite_service.py
│   ├── telegram_service.py
│   ├── postback_service.py
│   └── log_service.py
├── repositories/        # Data access layer
│   ├── base.py          # BaseRepository class
│   ├── user_repository.py
│   ├── withdrawal_repository.py
│   ├── prediction_repository.py
│   ├── invite_repository.py
│   ├── transaction_repository.py
│   └── log_repository.py
├── core/                # Core infrastructure
│   ├── database.py      # asyncpg connection pool
│   ├── exceptions.py    # Custom exception classes
│   ├── middleware.py    # CORS, error handling
│   └── security.py      # Authentication dependency
└── tests/               # pytest test suite
    ├── conftest.py      # Fixtures
    ├── test_auth.py
    ├── test_users.py
    ├── test_withdrawals.py
    ├── test_predictions.py
    └── test_postback.py
```

## Build/Lint/Test Commands

### Install Dependencies
```bash
pip install -r requirements.txt
```

### Run the Server
```bash
# Development with auto-reload
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Production
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

### Environment Variables Required
```bash
BOT_TOKEN=<telegram_bot_token>           # Required
DATABASE_URL=<postgresql_connection_url>  # Required
SUB_CHANNEL_ID=<telegram_channel_id>      # Optional, defaults to -1001783558982
```

### Testing
```bash
pytest app/tests/ -v                    # Run all tests
pytest app/tests/test_auth.py           # Run specific file
pytest app/tests/test_auth.py::test_validate_success  # Run single test
pytest app/tests/ -v --tb=short         # Shorter traceback
pytest app/tests/ --cov=app             # With coverage
```

### Linting
```bash
ruff check app/                         # Check all files
ruff check app/api/users.py             # Check specific file
ruff format app/                        # Format all files
```

## Code Style Guidelines

### Import Order
1. Standard library imports (sorted alphabetically)
2. Third-party imports
3. Local imports

```python
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.dependencies import get_user_service
from app.schemas.user import UserResponse
from app.services.user_service import UserService
```

### Formatting
- **Indentation**: 4 spaces
- **Line length**: ~88-100 characters (no strict limit, keep readable)
- **Quotes**: Double quotes for strings
- **Trailing commas**: Use in multi-line dicts/lists

### Type Hints
- Use type hints for all function parameters and return values
- Use Pydantic models for request/response validation
- Use `Optional[T]` or `T | None` for nullable types

```python
from typing import Optional

async def get_user_data(self, user_id: int) -> Optional[dict]:
    """Retrieve user data as a dictionary"""
```

### Naming Conventions
- **Functions/Methods**: `snake_case` (e.g., `get_user_data`, `create_withdraw_request`)
- **Variables**: `snake_case` (e.g., `user_id`, `bank_info`)
- **Constants**: `SCREAMING_SNAKE_CASE` (e.g., `BOT_TOKEN`, `TELEGRAM_API`)
- **Classes**: `PascalCase` (e.g., `UserService`, `UserRepository`)
- **Pydantic models**: `PascalCase` with descriptive suffixes (e.g., `UserResponse`, `WithdrawRequest`)

### FastAPI Patterns

#### Route Handlers
```python
from fastapi import APIRouter, Depends, Path

router = APIRouter(prefix="/users", tags=["users"])

@router.get("/{user_id}")
async def get_user(
    user_id: int = Path(..., gt=0),
    user_service: UserService = Depends(get_user_service),
) -> UserResponse:
    return await user_service.get_user(user_id)
```

#### Dependency Injection
```python
# app/dependencies.py
from fastapi import Depends
from app.core.database import get_db_pool
from app.repositories.user_repository import UserRepository
from app.services.user_service import UserService

def get_user_repository(pool = Depends(get_db_pool)) -> UserRepository:
    return UserRepository(pool)

def get_user_service(repo: UserRepository = Depends(get_user_repository)) -> UserService:
    return UserService(repo)
```

#### Authentication
```python
from fastapi import Depends
from app.core.security import require_auth

@router.get("/protected")
async def protected_endpoint(
    user_id: int = Depends(require_auth),
):
    # user_id is extracted from validated initData
    ...
```

### Error Handling
- Use FastAPI's `HTTPException` for HTTP errors
- Use custom exceptions in `app/core/exceptions.py` for business logic errors
- Global exception handler in middleware converts exceptions to JSON responses

```python
from fastapi import HTTPException

# In route handlers
raise HTTPException(status_code=404, detail="User not found")

# Custom exceptions
from app.core.exceptions import InsufficientBalanceError
raise InsufficientBalanceError("Balance too low for withdrawal")
```

### API Response Format
All endpoints return JSON with consistent structure using Pydantic models:
```python
# Success (defined in app/schemas/common.py)
{"ok": True, "data": {...}}
{"ok": True, "message": "Operation successful", "data": {...}}

# Error
{"ok": False, "error": "Error description"}
```

### Database Patterns
- Use parameterized queries with `$1, $2, ...` placeholders
- Use `ON CONFLICT DO NOTHING` for upserts
- Use transactions for multi-step operations
- Repository methods handle database connection management

```python
# In repository
async def create_with_transaction(self, user_id: int, amount: float) -> int:
    async with self.pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute(
                "UPDATE users SET balance = balance - $1 WHERE user_id = $2",
                amount, user_id
            )
            return await conn.fetchval("INSERT INTO ... RETURNING id", ...)
```

### Pydantic Schemas
```python
from pydantic import BaseModel, Field, field_validator

class WithdrawRequest(BaseModel):
    user_id: int = Field(..., gt=0)
    amount: float = Field(..., gt=0)
    bank_info: str | None = None

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, v: float) -> float:
        if v < 10000:
            raise ValueError("Minimum withdrawal is 10000")
        return v
```

### Git Commit Convention
Use conventional commits format:
```
fix: description of bug fix
feat: description of new feature
refactor: code restructuring without behavior change
test: adding or updating tests
docs: documentation updates
```

## Route Patterns

| Method | Path | Handler | Auth |
|--------|------|---------|------|
| POST | /validate | auth.validate | No |
| GET | /bank-account/{userId} | users.get_bank_account | Yes |
| PUT | /bank-account/{userId} | users.update_bank_account | Yes |
| GET | /userInfo/{userId} | users.get_user_info | Yes |
| PUT | /balance/{userId} | users.update_balance | Yes |
| GET | /withdraw-history/{userId} | withdrawals.get_history | Yes |
| POST | /withdraw-request | withdrawals.create_request | Yes |
| POST | /prediction | predictions.create_prediction | Yes |
| POST | /prediction-loto | predictions.create_loto | Yes |
| GET | /prediction/{userId} | predictions.get_predictions | Yes |
| GET | /prediction/today/{userId} | predictions.get_today | Yes |
| GET | /invites/{userId} | invites.get_invites | Yes |
| POST | /api/logs | logs.receive_logs | No |
| GET | /postback | postback.handle_postback | No (uses secure_hash) |

## Database Schema

Key tables: `users`, `invites`, `verify`, `minigame`, `withdraw_requests`, `transactions`, `logs`, `user_activity`, `xsmb_result`

## Common Patterns

### Adding a New Endpoint
1. Create/update Pydantic schemas in `app/schemas/`
2. Add repository methods in `app/repositories/` if needed
3. Add service methods in `app/services/`
4. Create route handler in `app/api/`
5. Register router in `app/api/router.py` if new file
6. Add `Depends(require_auth)` if authentication needed

### Adding Database Operations
1. Add method to appropriate repository in `app/repositories/`
2. Use `async with self.pool.acquire() as conn:`
3. Use parameterized queries
4. Return typed results (use Pydantic models or dicts)

### Adding Business Logic
1. Add method to appropriate service in `app/services/`
2. Inject required repositories via constructor
3. Handle errors with custom exceptions
4. Return Pydantic response models

### Testing New Features
1. Add test file in `app/tests/` or update existing
2. Use fixtures from `conftest.py` for mocking
3. Mock repository layer, test service logic
4. Run: `pytest app/tests/test_new.py -v`
