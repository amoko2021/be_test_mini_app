# AGENTS.md - Agentic Coding Guidelines

## Project Overview

Python async web API for a Telegram Mini App backend with FastAPI, asyncpg, Pydantic v2, and PostgreSQL.

## Architecture

Clean Architecture with separation of concerns:
- `app/api/` - Route handlers (Controllers)
- `app/schemas/` - Pydantic models (DTOs)
- `app/services/` - Business logic
- `app/repositories/` - Data access (asyncpg)
- `app/core/` - Infrastructure (database, security, middleware, exceptions)
- `app/tests/` - pytest test suite

## Commands

### Setup & Run
```bash
# Install dependencies
pip install -r requirements.txt

# Run server (hot reload)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Environment Variables
# BOT_TOKEN=<token> DATABASE_URL=<postgres_url> SUB_CHANNEL_ID=<id>
```

### Testing (Critical)
Always run tests before and after changes.

```bash
# Run all tests
pytest app/tests/ -v

# Run tests for a specific file
pytest app/tests/test_auth.py -v

# Run a single specific test case
pytest app/tests/test_auth.py::test_validate_success -v

# Run with coverage report
pytest app/tests/ --cov=app
```

### Linting & Formatting
```bash
# Check for linting errors
ruff check app/

# Auto-fix linting errors
ruff check app/ --fix

# Format code
ruff format app/
```

## Code Style

### Imports
Order: Standard lib -> Third-party -> Local.
```python
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.services.user_service import UserService
```

### Formatting
- **Indentation**: 4 spaces
- **Line Length**: ~88-100 chars
- **Quotes**: Double quotes (`"`)
- **Commas**: Trailing commas in multi-line structures

### Type Hints
Mandatory for all function arguments and return values.
```python
async def get_user(self, user_id: int) -> Optional[dict]:
    return None
```

### Naming
- **Variables/Functions**: `snake_case`
- **Classes/Models**: `PascalCase`
- **Constants**: `SCREAMING_SNAKE_CASE`
- **Files**: `snake_case.py`

## Error Handling

Use custom exceptions from `app/core/exceptions.py` instead of generic HTTPExceptions where possible.

- `AppException`: Base class
- `AuthenticationError` (401): Auth failed
- `AuthorizationError` (403): Access denied
- `NotFoundError` (404): Resource missing
- `ValidationError` (400): Bad input
- `ConflictError` (409): Duplicates
- `InsufficientBalanceError` (400): Specific logic error

**Example:**
```python
from app.core.exceptions import NotFoundError

if not user:
    raise NotFoundError(message=f"User {user_id} not found")
```

## FastAPI Patterns

### Route Handler
```python
from fastapi import APIRouter, Depends, Path
from app.schemas.user import UserResponse

router = APIRouter(prefix="/users", tags=["users"])

@router.get("/{user_id}")
async def get_user(
    user_id: int = Path(..., gt=0),
    service: UserService = Depends(get_user_service),
) -> UserResponse:
    return await service.get_user(user_id)
```

### Database Patterns
- Use `asyncpg` with connection pooling.
- Always use parameterized queries (`$1`, `$2`) to prevent SQL injection.
- Use transactions for multi-step operations.

```python
async with self.pool.acquire() as conn:
    async with conn.transaction():
        await conn.execute(
            "UPDATE users SET balance = balance - $1 WHERE id = $2", 
            amount, uid
        )
```

## Adding Features Workflow

1.  **Schema**: Define Pydantic models in `app/schemas/`.
2.  **Repository**: Add DB methods in `app/repositories/`.
3.  **Service**: Implement business logic in `app/services/`.
4.  **API**: Create route handler in `app/api/`.
5.  **Test**: Add unit/integration tests in `app/tests/`.

## Git Commits

Format: `type: description`

Types:
- `feat`: New feature
- `fix`: Bug fix
- `refactor`: Code restructuring
- `test`: Adding/updating tests
- `docs`: Documentation changes
- `chore`: Maintenance/config

## Key Tables
`users`, `invites`, `verify`, `minigame`, `withdraw_requests`, `transactions`, `logs`, `user_activity`, `xsmb_result`, `predictions`

## Agent Guidelines
1.  **Test First**: If fixing a bug, create a reproduction test case first.
2.  **No Broken Windows**: Ensure `ruff check` and `pytest` pass before finishing.
3.  **Minimal Changes**: Modify only what is necessary.
4.  **Context Aware**: Read related files (service, repo, schema) before modifying an endpoint.
