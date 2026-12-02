# Project Context

## 1. Project Overview
`be_test_mini_app` is an asynchronous Python backend API for a Telegram Mini App. It provides:
- Telegram WebApp `initData` authentication
- User profile, balance, coins, ticket, language, and bank account management
- Withdrawal requests with atomic balance deduction
- Daily XSMB lottery predictions (free daily predictions only; hourly tournaments & ticket predictions disabled)
- Referral/invite tracking and reward distribution
- Survey platform postback webhook processing
- Frontend log aggregation and real-time WebSocket updates

There is no frontend or UI layer in this repository.

## 2. Tech Stack
- **Language / Runtime**: Python 3.11+ (Docker image uses `python:3.11-slim`; local environment verified on Python 3.13)
- **Web Framework**: FastAPI (`>=0.109.0`), Uvicorn (`>=0.27.0`)
- **Database**: PostgreSQL (`postgres:15-alpine` in Docker Compose) with raw `asyncpg` (`>=0.29.0`, no ORM)
- **Cache / Locks / Pub/Sub**: Redis (`redis>=5.0.1` via `redis.asyncio`)
- **Validation & Config**: Pydantic v2 (`>=2.5.0`), `pydantic-settings` (`>=2.1.0`)
- **HTTP Client**: `httpx` (`>=0.26.0`) for Telegram Bot API and external XSMB API calls
- **Scheduling**: `apscheduler` (`>=3.10.0`, `AsyncIOScheduler`)
- **Timezone**: `pytz` (`Asia/Ho_Chi_Minh`)
- **Testing & Linting**: `pytest`, `pytest-asyncio`, `pytest-cov`, `ruff`

## 3. Project Structure
```text
be_test_mini_app/
├── app/
│   ├── main.py              # FastAPI app factory, lifespan (DB, Redis, WS Pub/Sub, APScheduler)
│   ├── config.py            # Pydantic Settings (env vars & defaults)
│   ├── dependencies.py      # FastAPI Depends() providers for repos & services
│   ├── api/                 # Route handlers (auth, users, withdrawals, predictions, tournaments, invites, postback, logs, jobs, router)
│   ├── core/                # Infrastructure (database, redis, security, middleware, exceptions, websocket)
│   ├── schemas/             # Pydantic v2 request/response DTOs
│   ├── services/            # Business logic & orchestration
│   ├── repositories/        # asyncpg raw SQL data access layer
│   ├── jobs/                # Scheduled/manual background jobs (xsmb_job, tournament_job)
│   └── tests/               # pytest suite & conftest.py
├── migrations/              # SQL migration scripts (002..010)
├── Dockerfile               # Multi-stage Python 3.11-slim build
├── docker-compose.yml       # app + postgres:15-alpine services
├── requirements.txt         # Python dependencies
└── .env.example             # Sample environment variables
```

## 4. Architecture
The codebase uses a layered architecture separating HTTP transport, business logic, and data access:
- **API Layer (`app/api/`)**: Thin FastAPI `APIRouter` handlers that validate input via Pydantic schemas, enforce auth via `require_auth`, call services, and return `APIResponse[T]`.
- **Service Layer (`app/services/`)**: Business rules, Redis distributed locking, Pub/Sub publishing, Telegram notifications, and external API calls. Raises `AppException` subclasses rather than `HTTPException`.
- **Repository Layer (`app/repositories/`)**: `BaseRepository` subclasses executing parameterized `asyncpg` SQL queries against the shared connection pool.
- **Core Infrastructure (`app/core/`)**: Connection pool lifecycle (`Database`), Redis client (`RedisManager`), WebSocket manager + Redis Pub/Sub listener (`ConnectionManager`), `tma` auth (`require_auth`), CORS/proxy middleware, and global exception handlers.
- **Background Jobs (`app/jobs/`)**: Standalone-capable async entry points scheduled in `app/main.py` via `AsyncIOScheduler` and also triggerable via `app/api/jobs.py`.

## 5. Important Modules
- `app/core/`: Database pool initialization, Redis client, `AppException` hierarchy, global middleware, WebSocket `ws_manager`, and `tma` security dependency.
- `app/api/`: 9 route modules aggregated in `app/api/router.py` (`auth`, `users`, `withdrawals`, `predictions`, `invites`, `postback`, `logs`, `jobs`, `tournaments`).
- `app/services/`: Core domain services (`AuthService`, `UserService`, `WithdrawalService`, `PredictionService`, `TournamentService`, `LotteryService`, `PostbackService`, `InviteService`, `LogService`, `TelegramService`).
- `app/repositories/`: 7 repositories (`UserRepository`, `WithdrawalRepository`, `PredictionRepository`, `TournamentRepository`, `InviteRepository`, `TransactionRepository`, `LogRepository`) inheriting `BaseRepository`.
- `app/jobs/`: `xsmb_job.py` (daily 18:45 VN XSMB check) and `tournament_job.py` (hourly at minute 45).

## 6. Important Files
- [app/main.py](file:///c:/Users/My/Desktop/be_test_mini_app/app/main.py) — Lazy FastAPI factory (`create_app`/`get_app`) and `lifespan` startup/shutdown.
- [app/config.py](file:///c:/Users/My/Desktop/be_test_mini_app/app/config.py) — `Settings` class and cached `get_settings()`.
- [app/dependencies.py](file:///c:/Users/My/Desktop/be_test_mini_app/app/dependencies.py) — All `Annotated[..., Depends(...)]` aliases for repositories and services.
- [app/core/database.py](file:///c:/Users/My/Desktop/be_test_mini_app/app/core/database.py) — `Database` pool manager (`ssl="require"`) and startup `CREATE TABLE IF NOT EXISTS` statements.
- [app/core/security.py](file:///c:/Users/My/Desktop/be_test_mini_app/app/core/security.py) — `require_auth` (`Authorization: tma <initData>`) and `optional_auth`.
- [app/core/middleware.py](file:///c:/Users/My/Desktop/be_test_mini_app/app/core/middleware.py) — CORS, `ProxyHeadersMiddleware`, and `AppException` / `Exception` handlers.
- [app/core/websocket.py](file:///c:/Users/My/Desktop/be_test_mini_app/app/core/websocket.py) — `ws_manager` broadcasting Redis `tournament_updates` messages to WebSocket clients.
- [app/services/prediction_service.py](file:///c:/Users/My/Desktop/be_test_mini_app/app/services/prediction_service.py) — Daily XSMB predictions (with `18:00`–`18:59` VN cutoff), legacy predictions, and invite reward trigger.
- [app/services/lottery_service.py](file:///c:/Users/My/Desktop/be_test_mini_app/app/services/lottery_service.py) — Fetches external XSMB results (`api-xsmb-today.onrender.com`), calculates daily Coin rewards, logs transactions, and notifies users/channel.

## 7. Data Flow
1. **Standard Authenticated Request**:
   `HTTP Request (Authorization: tma <initData>)` → `require_auth` (`AuthService.validate_init_data`) → Route handler (`app/api/*`) → Service (`app/services/*`) → Repository (`app/repositories/*`) → `asyncpg.Pool` → `APIResponse(ok=True, data=...)` (or `AppException` → `middleware.py` JSON error).
2. **Real-Time Updates**:
   `WithdrawalService` / `PostbackService` / `TournamentService` / `LotteryService` → `redis_client.publish("tournament_updates", json)` → `ws_manager._listen_to_redis()` → `ws_manager.broadcast()` → Connected WebSocket clients (`/ws/tournaments` or `/tournaments/ws/tournaments`).
3. **Background Jobs**:
   `AsyncIOScheduler` (or `POST /jobs/trigger-*`) → `app/jobs/*` → Service acquires Redis lock → Queries/updates DB via repositories → Sends Telegram notifications → Publishes Redis Pub/Sub event.

## 8. Coding Conventions
- **Formatting & Linting**: PEP 8 via `ruff` (`ruff check app/`, `ruff format app/`), 4-space indentation, double quotes.
- **Naming**: `snake_case` for files, functions, variables; `PascalCase` for classes and Pydantic models; `SCREAMING_SNAKE_CASE` for constants.
- **Type Hints**: Used across function signatures and DI aliases (`Annotated[..., Depends(...)]`).
- **Response Envelope**: Routes return `APIResponse[T]` (`ok`, `message`, `data`, `total`), except `/postback` and `/jobs/*` which return plain dicts, and `/health`.
- **Error Handling**: Services raise `AppException` subclasses (`NotFoundError`, `ValidationError`, `ConflictError`, `AuthenticationError`, `AuthorizationError`, `InsufficientBalanceError`, `InvalidHashError`, `DataExpiredError`); global handler formats `{"ok": False, "error": ..., "details": ...}`.

## 9. Important Constraints
- **Async Everywhere**: All DB, Redis, and HTTP (`httpx`) operations are `async`/`await`.
- **Parameterized SQL Only**: Always use `asyncpg` placeholders (`$1`, `$2`, ...) via `BaseRepository` or `pool.acquire()`.
- **No `HTTPException` in Services**: Services must raise `AppException` subclasses; `app/api/jobs.py` is the only route module currently raising `HTTPException`.
- **Distributed Locks for Critical Mutations**: Withdrawals, postbacks, tournament processing, and daily XSMB processing use Redis locks (`redis_client.lock(...)`) to prevent race conditions.
- **Schema Split**: `Database._create_tables()` does **not** create `predictions` or `tournaments` tables; those are defined in `migrations/002_*.sql` through `migrations/010_*.sql`.

## 10. Build / Run / Test
- **Install dependencies**: `pip install -r requirements.txt`
- **Run server**: `uvicorn app.main:get_app --host 0.0.0.0 --port 8000 --factory` (or `uvicorn app.main:app --reload --host 0.0.0.0 --port 8000` / `python -m app.main`)
- **Docker**: `docker-compose up --build` (Note: `docker-compose.yml` does not define a Redis service, though `app/main.py` connects to `REDIS_URL` on startup)
- **Lint & Format**: `ruff check app/` and `ruff format app/`
- **Tests**: `pytest app/tests/ -v` (uses `conftest.py` to mock Redis and `app.state.pool`; individual service tests mock repositories). *Note: Current `ruff check app/` reports 5 lint issues (`F401`, `E722`), and `pytest` was observed to hang during `test_lottery.py::TestLotteryService::test_award_user_large_win_notification` in this environment.*

## 11. Current Implementation Status
- **Implemented**: Auth (`POST /validate`), User & bank/coins/language/membership endpoints, Withdrawals with atomic deduction & Redis lock, Daily XSMB Predictions (`GET /my-predictions`, `GET /my-predictions/result`, `POST /my-predictions`, `DELETE /my-predictions/{id}`, `GET /total-predictions`, plus legacy `minigame` endpoints), Daily XSMB job (`18:45` VN), Invites, Survey Postback (`GET /postback`), Frontend Logs (`POST /api/logs`), Manual XSMB job trigger (`/jobs/trigger-xsmb-check`), Health check (`/health`).
- **Disabled / Removed**: Hourly Tournaments (`/tournaments/*`, `/ws/tournaments`, `/tournaments/ws/tournaments`, `POST /jobs/trigger-tournament-process`, `tournament_process` cron) and Ticket Predictions (`POST /my-predictions/ticket`, `POST /ticket/add/{user_id}`, `PUT /ticket/{user_id}`, `using_ticket=true`).
- **Partially Implemented / Unused**:
  - `WithdrawalService.mark_as_paid` / `mark_as_canceled` exist in service/repo layers but have no API endpoints.
  - `LogService.get_recent_logs` / `get_error_logs` exist in service/repo layers but have no API endpoints.
  - `InviteService.create_invite` exists in service/repo layers but has no API endpoint (invites are read via `GET /invites/{user_id}` and rewarded in `PredictionService._process_invite_reward`).
  - `xsmb_result` and `verify` tables are created in `Database._create_tables()` but have no active repositories/services in `app/`.
  - `app/core/database.py` hardcodes `ssl="require"` in `asyncpg.create_pool`, which may fail against local/Docker PostgreSQL instances without SSL.

## 12. Known TODOs / Technical Debt
- No explicit `TODO`/`FIXME`/`XXX`/`HACK` comments exist in `app/`.
- **Default Secrets in Config**: `app/config.py` has hardcoded default values for `app_secure_hash`, `sub_channel_id`, and `channel_id`.
- **Legacy Coexistence**: `minigame` table and `/prediction`, `/prediction-loto`, `/prediction/{user_id}`, `/prediction/today/{user_id}` remain alongside the newer `predictions` and `tournaments` system.
- **Unauthenticated Job & User-ID Mismatch**: `/jobs/*` endpoints have no auth dependency; several `/userInfo/{user_id}`, `/balance/{user_id}`, `/withdraw-request` endpoints accept `user_id` in path/body without verifying it matches `auth.user_id`.
- **Pre-existing Lint Issues**: 4 unused imports (`F401`) and 1 bare `except:` (`E722` in `app/services/tournament_service.py:279`).

## 13. Important Architectural Decisions
- **Raw `asyncpg` without ORM**: Chosen for direct SQL control and async pool performance; multi-step writes (e.g. withdrawals) use `async with conn.transaction():`.
- **Lazy FastAPI App Creation**: `app/main.py` exposes `create_app()` and `get_app()` with `__getattr__("app")` so tests and tools can import `create_app` without requiring live DB/Redis connections at import time.
- **Redis Pub/Sub for WebSockets**: Services publish JSON events to the `tournament_updates` Redis channel rather than calling `ws_manager` directly, allowing background jobs and multiple workers to broadcast updates.
- **Single Prediction Mode (Daily XSMB)**: Free daily predictions (`using_ticket=False`, `tournament_id=None`) target the daily XSMB window (19:00 previous day to 18:00 today, `Asia/Ho_Chi_Minh`); creating/deleting is closed during `18:00`–`18:59` VN time. Container (`Dockerfile`), `AsyncIOScheduler`, and `asyncpg` pool (`server_settings={"timezone": "Asia/Ho_Chi_Minh"}`) all enforce Vietnam timezone.

## 14. Rules for AI Agents
- **Follow Layer Boundaries**: Keep routes thin (`app/api/`), business logic in `app/services/`, and SQL exclusively in `app/repositories/`.
- **Consult Specialized Rules**: Read the relevant files in `.agents/rules/` (`architecture.md`, `api.md`, `database.md`, `security.md`, `notifications.md`, `testing.md`) before modifying those subsystems.
- **Preserve Compatibility**: Do not break `APIResponse[T]` shapes or legacy endpoints unless explicitly requested.
- **Never Hardcode Secrets**: Use `Settings` in `app/config.py` and `.env` for tokens, hashes, and URLs.
- **Verify Before Finishing**: Run `ruff check app/` and relevant `pytest` targets after changes.
