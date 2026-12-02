---
trigger: model_decision
description: "Use when writing, running, or debugging pytest unit/integration tests or running ruff."
---

# Rule: Testing & Linting

## Test Setup (`app/tests/conftest.py`)
- Environment defaults (`BOT_TOKEN`, `DATABASE_URL`) are set in `conftest.py` before importing `app.main`.
- `patch_redis` is an `autouse=True` fixture that monkeypatches `get_redis` across `app.core.redis`, `tournament_service`, `lottery_service`, `postback_service`, and `withdrawal_service` with an `AsyncMock` Redis client and `lock`/`publish` mocks. If you add a new service that imports `get_redis`, also patch it in `conftest.py` or in your test.
- `app` fixture calls `create_app()` and attaches `mock_pool` (`app.state.pool`) and `test_settings` (`app.state.settings`) without running real DB/Redis connections.

## Unit & API Testing Patterns
- **Service tests** (`test_auth.py`, `test_lottery.py`, `test_tournaments.py`, etc.): Instantiate services directly with `MagicMock(spec=...)` / `AsyncMock` repositories.
- **API tests**: Use `TestClient(app)` (`client` fixture) or `AsyncClient(app=app, base_url="http://test")` (`async_client` fixture) with `app.dependency_overrides` or patched services.
- **Async tests**: Decorate with `@pytest.mark.asyncio` (`pytest-asyncio` runs in `Mode.STRICT`).

## Commands
- Run all tests: `pytest app/tests/ -v`
- Run a single file: `pytest app/tests/test_auth.py -v`
- Lint check: `ruff check app/`
- Auto-fix & format: `ruff check app/ --fix` and `ruff format app/`
