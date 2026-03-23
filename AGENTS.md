# AGENTS.md - Agentic Coding Guidelines

## Project Overview
Python async web API for a Telegram Mini App backend using FastAPI, asyncpg, Pydantic v2, and PostgreSQL.
Key features: User management, Lottery/Minigames (XSMB), Withdrawals, Bank Management, and Telegram Bot integration.

## Architecture & Directory Structure
Clean Architecture with strict separation of concerns:
- `app/api/` - Route handlers (Controllers). Depends on Services.
- `app/schemas/` - Pydantic models (DTOs) for request/response validation.
- `app/services/` - Business logic (Lottery, User, Auth). Depends on Repositories.
- `app/repositories/` - Data access layer (asyncpg raw SQL). No business logic here.
- `app/jobs/` - Scheduled background tasks (APScheduler).
- `app/core/` - Infrastructure (DB, Security, Middleware, Exceptions, Config).
- `app/tests/` - pytest test suite. Mirrors the `app/` directory structure.
- `migrations/` - Database schema migrations (if applicable).

## Development Commands

### Testing (Critical)
**Rule:** Always run tests before and after changes. Use TDD when fixing bugs.
```bash
# Run all tests
pytest app/tests/ -v

# Run tests for a specific file
pytest app/tests/test_auth.py -v

# Run a single specific test case (Most useful for TDD)
pytest app/tests/test_auth.py::test_validate_success -v

# Run tests matching a keyword expression
pytest -k "user or auth" -v

# Run tests and drop into debugger on failure
pytest --pdb -v

# Run with coverage report
pytest app/tests/ --cov=app --cov-report=term-missing
```

### Linting & Formatting
**Rule:** Code must be linted and formatted before committing. No exceptions.
```bash
# Check for linting errors
ruff check app/

# Auto-fix linting errors (do this first)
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
from typing import Optional, List, Dict, Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.services.user_service import UserService
from app.core.exceptions import NotFoundError
```

### 2. Formatting & Naming
- **Style**: Follow PEP 8 via `ruff`.
- **Indentation**: 4 spaces.
- **Quotes**: Double quotes (`"`) for strings, single quotes (`'`) only if nesting.
- **Variables/Functions**: `snake_case`.
- **Classes/Models**: `PascalCase`.
- **Constants**: `SCREAMING_SNAKE_CASE`.
- **Files/Modules**: `snake_case.py`.
- **Docstrings**: Use Google style docstrings for complex functions/classes.

### 3. Type Hints
**Mandatory** for all function arguments and return values. Use `typing` module.
```python
async def get_user_balance(self, user_id: int) -> float:
    return 0.0
```

### 4. Error Handling
Use custom exceptions from `app/core/exceptions.py`. Do not return raw `HTTPException` from services.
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
- **Safety**: ALWAYS use parameterized queries (`$1`, `$2`) to prevent SQL injection.
- **Transactions**: Use `async with conn.transaction():` for multi-step writes.
- **Connection Pool**: Always use the injected connection pool from `app.core.database`.

```python
async def update_balance(self, user_id: int, amount: float) -> None:
    async with self.pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute(
                "UPDATE users SET balance = balance + $1 WHERE user_id = $2",
                amount, user_id
            )
```

### 6. FastAPI & Dependency Injection
- Use `Depends()` for injecting services and repositories into route handlers.
- Keep route handlers thin: parse request -> call service -> return response.

### 7. Pydantic v2
- Use `model_validator` and `field_validator` for complex validation.
- Use `Field` for metadata and simple validation (e.g., `Field(ge=0)`).

## Testing Strategy
- **Unit Tests**: Test services by mocking repositories. Test repositories against a real (test) database.
- **Integration Tests**: Test API endpoints using `httpx.AsyncClient` and a test database.
- **Fixtures**: Use `conftest.py` for shared fixtures (e.g., test database setup, mock users, authenticated clients).

## Feature Implementation Workflow
1.  **Schema**: Define Pydantic models in `app/schemas/` (Request and Response models).
2.  **Repository**: Implement SQL queries in `app/repositories/`.
3.  **Service**: Implement business logic in `app/services/`.
4.  **API**: Create route handler in `app/api/` and wire up dependencies.
5.  **Test**: Add unit tests in `app/tests/` mocking the repository layer if testing services, or using a test DB if testing repositories.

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

## Agent Rules (CRITICAL)
1.  **Test First**: If fixing a bug, create a reproduction test case first. Ensure it fails, then fix the bug, then ensure it passes.
2.  **No Broken Windows**: Ensure `ruff check` and `pytest` pass before finishing any task.
3.  **Minimal Changes**: Modify only what is necessary to achieve the goal. Do not refactor unrelated code.
4.  **Context Aware**: Read related files (service, repo, schema) before modifying an endpoint. Use `grep` or `rg` to find usages.
5.  **Security**: Never commit secrets or hardcode credentials. Use `app/config.py` and `.env` for environment variables.
6.  **Propose Before Executing**: For large architectural changes, outline the plan and ask for user confirmation.
7.  **Mocking**: When writing tests for services, mock the repository layer using `pytest-mock` or `unittest.mock`.
8.  **Async/Await**: Remember this is an async codebase. Ensure `await` is used for all DB calls and async functions.