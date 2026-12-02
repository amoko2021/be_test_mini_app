---
trigger: model_decision
description: "Use when modifying application structure, dependency injection, startup/shutdown lifecycle, background jobs, or exception handling."
---

# Rule: Architecture & Dependency Injection

## Layer Responsibilities
- **`app/api/`**: Parse request parameters/bodies via `app/schemas/`, inject dependencies via `app/dependencies.py` type aliases (`UserServiceDep`, `PredictionServiceDep`, etc.), call a single service method where possible, and return `APIResponse(ok=True, ...)`.
- **`app/services/`**: Implement business logic, validation, Redis locks, Telegram notifications, and Redis Pub/Sub publishing. Never import `fastapi.HTTPException` or write raw SQL (note: `TournamentService` currently calls `tournament_repo.fetch_all(...)` directly in one place for Loto participants — prefer adding repository methods instead of repeating this).
- **`app/repositories/`**: Inherit `BaseRepository` (`app/repositories/base.py`) and encapsulate all `asyncpg` SQL queries. Return plain `dict`, `list[dict]`, primitives, or `None`.

## Application Lifecycle & Lazy Factory
- `app/main.py` uses `create_app()` and `get_app()` with module-level `__getattr__("app")` so tests can import `create_app` without triggering env/DB initialization.
- `lifespan(app)` initializes:
  1. `Database(settings).connect()` → sets `app.state.db`, `app.state.pool`, `app.state.settings`.
  2. `RedisManager(settings).connect()` → sets `app.state.redis`.
  3. `ws_manager.start_pubsub_listener()` → subscribes to Redis `"tournament_updates"`.
  4. `AsyncIOScheduler` (timezone `Asia/Ho_Chi_Minh`):
     - `xsmb_check`: `run_lottery_check` daily at `18:45`.
     - `tournament_process`: `process_tournaments` hourly at minute `45`.

## Dependency Injection (`app/dependencies.py`)
- Repositories are instantiated per-request with `PoolDep` (`request.app.state.pool`).
- `TelegramService` is a module-level singleton (`_telegram_service`) cached via `get_telegram_service(settings)` to preserve its `asyncio.Semaphore(settings.telegram_rate_limit)`.
- Always use the `Annotated[..., Depends(...)]` aliases defined in `app/dependencies.py` when adding new routes.

## Error Handling (`app/core/exceptions.py`, `app/core/middleware.py`)
- Raise `AppException` subclasses from services (`AuthenticationError` 401, `AuthorizationError` 403, `InvalidHashError` 403, `DataExpiredError` 401, `NotFoundError` 404, `ValidationError` 400, `ConflictError` 409, `InsufficientBalanceError` 400).
- Global exception handlers in `setup_exception_handlers` serialize `AppException` to `{"ok": False, "error": exc.message, "details": ...}` and unexpected `Exception` to HTTP 500 `{"ok": False, "error": "Internal server error"}`.

## Background Jobs (`app/jobs/`)
- `xsmb_job.py` and `tournament_job.py` are designed to run both inside the FastAPI process (via APScheduler or `POST /jobs/*`) and as standalone scripts (`python -m app.jobs.xsmb_job`). They check `get_pool()` / `get_redis()` and initialize/teardown connections only if not already running.
