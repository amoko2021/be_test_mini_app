"""
Tests for authentication service.
"""

import hmac
import hashlib
import time
import json
from urllib.parse import urlencode

import pytest

from app.services.auth_service import AuthService
from app.config import Settings
from app.core.exceptions import AuthenticationError, DataExpiredError


class TestAuthService:
    """Tests for AuthService."""

    @pytest.fixture
    def settings(self) -> Settings:
        """Create test settings."""
        return Settings(
            bot_token="test_bot_token",
            database_url="postgresql://test:test@localhost/test",
        )

    @pytest.fixture
    def auth_service(self, settings: Settings) -> AuthService:
        """Create AuthService instance."""
        return AuthService(settings)

    def create_valid_init_data(self, bot_token: str, user_id: int = 123456) -> str:
        """Create valid initData with proper hash."""
        data = {
            "user": json.dumps({"id": user_id, "first_name": "Test"}),
            "auth_date": str(int(time.time())),
        }

        data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(data.items()))
        secret_key = hmac.new(
            b"WebAppData", bot_token.encode(), hashlib.sha256
        ).digest()
        hash_value = hmac.new(
            secret_key, data_check_string.encode(), hashlib.sha256
        ).hexdigest()

        data["hash"] = hash_value
        return urlencode(data)

    def test_validate_valid_init_data(self, auth_service: AuthService):
        """Test validation of valid initData."""
        init_data = self.create_valid_init_data("test_bot_token")
        result = auth_service.validate_init_data(init_data)

        assert "user" in result
        assert result["user"]["id"] == 123456

    def test_validate_missing_hash(self, auth_service: AuthService):
        """Test validation fails when hash is missing."""
        init_data = "user=%7B%22id%22%3A123%7D&auth_date=1704067200"

        with pytest.raises(AuthenticationError) as exc_info:
            auth_service.validate_init_data(init_data)

        assert "Missing hash" in str(exc_info.value)

    def test_validate_invalid_hash(self, auth_service: AuthService):
        """Test validation fails with invalid hash."""
        init_data = "user=%7B%22id%22%3A123%7D&auth_date=1704067200&hash=invalid"

        with pytest.raises(AuthenticationError) as exc_info:
            auth_service.validate_init_data(init_data)

        assert "Invalid hash" in str(exc_info.value)

    def test_validate_expired_data(self, auth_service: AuthService, settings: Settings):
        """Test validation fails when data is expired."""
        # Create init data with old auth_date
        data = {
            "user": json.dumps({"id": 123456, "first_name": "Test"}),
            "auth_date": str(int(time.time()) - 100000),  # Very old
        }

        data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(data.items()))
        secret_key = hmac.new(
            b"WebAppData", settings.bot_token.encode(), hashlib.sha256
        ).digest()
        hash_value = hmac.new(
            secret_key, data_check_string.encode(), hashlib.sha256
        ).hexdigest()

        data["hash"] = hash_value
        init_data = urlencode(data)

        with pytest.raises(DataExpiredError):
            auth_service.validate_init_data(init_data)

    def test_extract_user_id(self, auth_service: AuthService):
        """Test extracting user ID from parsed data."""
        parsed_data = {"user": {"id": 123456789, "first_name": "Test"}}
        user_id = auth_service.extract_user_id(parsed_data)
        assert user_id == 123456789

    def test_extract_user_id_missing(self, auth_service: AuthService):
        """Test extracting user ID when missing."""
        parsed_data = {"auth_date": 1704067200}

        with pytest.raises(AuthenticationError):
            auth_service.extract_user_id(parsed_data)
