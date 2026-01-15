# AGENTS.md - Agentic Coding Guidelines

## Project Overview
Python async web API for a Telegram Mini App backend using FastAPI, asyncpg, Pydantic v2, and PostgreSQL.
Key features: User management, Lottery/Minigames (XSMB), Withdrawals, and Telegram Bot integration.

## Architecture
Clean Architecture with separation of concerns:
- `app/api/` - Route handlers (Controllers)
- `app/schemas/` - Pydantic models (DTOs)
- `app/services/` - Business logic (Lottery, User, Auth)
- `app/repositories/` - Data access layer (asyncpg raw SQL)
- `app/jobs/` - Scheduled background tasks (APScheduler)
- `app/core/` - Infrastructure (DB, Security, Middleware, Exceptions)
- `app/tests/` - pytest test suite

## Development Commands

### Testing (Critical)
**Rule:** Always run tests before and after changes.
```bash
# Run all tests
pytest app/tests/ -v

# Run tests for a specific file
pytest app/tests/test_auth.py -v

# Run a single specific test case (Most useful for TDD)
pytest app/tests/test_auth.py::test_validate_success -v

# Run with coverage
pytest app/tests/ --cov=app
```

### Linting & Formatting
**Rule:** Code must be linted and formatted before committing.
```bash
# Check for linting errors
ruff check app/

# Auto-fix linting errors
ruff check app/ --fix

# Format code
ruff format app/
```

### Run Server
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## Code Style Guidelines

### 1. Imports
Group order: Standard lib -> Third-party -> Local application.
```python
import asyncio
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.services.user_service import UserService
```

### 2. Formatting & Naming
- **Style**: Follow PEP 8 via `ruff`.
- **Indentation**: 4 spaces.
- **Quotes**: Double quotes (`"`).
- **Variables/Functions**: `snake_case`.
- **Classes/Models**: `PascalCase`.
- **Constants**: `SCREAMING_SNAKE_CASE`.
- **Files**: `snake_case.py`.

### 3. Type Hints
**Mandatory** for all function arguments and return values.
```python
async def get_user_balance(self, user_id: int) -> float:
    return 0.0
```

### 4. Error Handling
Use custom exceptions from `app/core/exceptions.py`.
- `AppException`: Base class
- `NotFoundError` (404)
- `ValidationError` (400)
- `ConflictError` (409)
- `AuthenticationError` (401)

**Pattern:**
```python
if not user:
    raise NotFoundError(message=f"User {user_id} not found")
```

### 5. Database Patterns (asyncpg)
- **No ORM**: Use raw SQL with `asyncpg`.
- **Safety**: ALWAYS use parameterized queries (`$1`, `$2`).
- **Transactions**: Use `async with conn.transaction():` for multi-step writes.

```python
async def update_balance(self, user_id: int, amount: float):
    await self.execute(
        "UPDATE users SET balance = balance + $1 WHERE user_id = $2",
        amount, user_id
    )
```

## Feature Implementation Workflow
1.  **Schema**: Define Pydantic models in `app/schemas/`.
2.  **Repository**: Implement SQL queries in `app/repositories/`.
3.  **Service**: Implement business logic in `app/services/`.
4.  **API**: Create route handler in `app/api/`.
5.  **Test**: Add unit tests in `app/tests/`.

## Scheduled Jobs
- Located in `app/jobs/`.
- Managed by `APScheduler` in `app/main.py`.
- Trigger manually via API: `POST /api/v1/jobs/trigger-xsmb-check`.

## Git Conventions
Format: `type: description`
- `feat`: New feature
- `fix`: Bug fix
- `refactor`: Code restructuring
- `test`: Adding/updating tests
- `docs`: Documentation
- `chore`: Config/Maintenance

## Agent Rules
1.  **Test First**: If fixing a bug, create a reproduction test case first.
2.  **No Broken Windows**: Ensure `ruff check` and `pytest` pass before finishing.
3.  **Minimal Changes**: Modify only what is necessary.
4.  **Context Aware**: Read related files (service, repo, schema) before modifying an endpoint.
5.  **Security**: Never commit secrets. Use `app/config.py` for env vars.
