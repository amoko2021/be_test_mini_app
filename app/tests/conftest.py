"""
Pytest configuration and shared fixtures.
"""

import asyncio
import os
from typing import AsyncGenerator, Generator
from unittest.mock import AsyncMock, MagicMock

# Set environment variables BEFORE importing app modules
os.environ.setdefault("BOT_TOKEN", "test_bot_token_123")
os.environ.setdefault("DATABASE_URL", "postgresql://test:test@localhost:5432/test")

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from httpx import AsyncClient

from app.main import create_app
from app.config import Settings
from app.core.redis import get_redis


@pytest.fixture(autouse=True)
def patch_redis(monkeypatch):
    """Automatically patch Redis for all tests."""
    mock_redis = AsyncMock()
    # Mock lock as a normal method returning a mock lock object
    mock_lock = AsyncMock()
    mock_lock.acquire.return_value = True
    mock_lock.release = AsyncMock()
    mock_lock.__aenter__ = AsyncMock(return_value=mock_lock)
    mock_lock.__aexit__ = AsyncMock(return_value=None)
    
    mock_redis.lock = MagicMock(return_value=mock_lock)
    mock_redis.publish = AsyncMock()
    
    async def mock_get_redis():
        return mock_redis
        
    monkeypatch.setattr("app.core.redis.get_redis", mock_get_redis)
    monkeypatch.setattr("app.services.tournament_service.get_redis", mock_get_redis)
    monkeypatch.setattr("app.services.lottery_service.get_redis", mock_get_redis)
    monkeypatch.setattr("app.services.postback_service.get_redis", mock_get_redis)
    monkeypatch.setattr("app.services.withdrawal_service.get_redis", mock_get_redis)
    return mock_redis


@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """Create event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def test_settings() -> Settings:
    """Create test settings."""
    return Settings(
        bot_token="test_bot_token_123",
        database_url="postgresql://test:test@localhost:5432/test",
        debug=True,
    )


@pytest.fixture
def mock_pool() -> MagicMock:
    """Create mock database pool."""
    pool = MagicMock()
    pool.acquire = MagicMock(return_value=AsyncMock())
    return pool


@pytest.fixture
def app(mock_pool: MagicMock, test_settings: Settings):
    """Create test FastAPI app."""
    app = create_app()
    app.state.pool = mock_pool
    app.state.settings = test_settings
    return app


@pytest.fixture
def client(app) -> Generator[TestClient, None, None]:
    """Create sync test client."""
    with TestClient(app) as client:
        yield client


@pytest_asyncio.fixture
async def async_client(app) -> AsyncGenerator[AsyncClient, None]:
    """Create async test client."""
    async with AsyncClient(app=app, base_url="http://test") as client:
        yield client


@pytest.fixture
def valid_init_data() -> str:
    """
    Return a sample initData string for testing.
    Note: This won't pass real validation without proper hash.
    """
    return (
        "user=%7B%22id%22%3A123456789%2C%22first_name%22%3A%22Test%22%7D&"
        "auth_date=1704067200&"
        "hash=abcd1234"
    )


@pytest.fixture
def auth_header(valid_init_data: str) -> dict:
    """Create Authorization header with initData."""
    return {"Authorization": f"tma {valid_init_data}"}


@pytest.fixture
def mock_user_data() -> dict:
    """Sample user data from database."""
    return {
        "user_id": 123456789,
        "balance": 10000.0,
        "wallet": "NGUYEN VAN A - 1234567890 - VIETCOMBANK",
        "join_date": "2024-01-01",
        "language": "vi",
    }


@pytest.fixture
def mock_bank_account() -> dict:
    """Sample bank account data."""
    return {
        "accountName": "NGUYEN VAN A",
        "accountNumber": "1234567890",
        "bankName": "VIETCOMBANK",
    }


@pytest.fixture
def mock_withdraw_request() -> dict:
    """Sample withdrawal request data."""
    return {
        "userId": 123456789,
        "amount": 5000.0,
        "bank_account": {
            "accountName": "NGUYEN VAN A",
            "accountNumber": "1234567890",
            "bankName": "VIETCOMBANK",
        },
    }


@pytest.fixture
def mock_prediction_request() -> dict:
    """Sample prediction request data."""
    return {
        "userId": 123456789,
        "guessNumber": "42",
    }
