"""
Authentication service for Telegram WebApp initData validation.
"""

import hashlib
import hmac
import json
import time
from typing import Any
from urllib.parse import parse_qs

from app.config import Settings
from app.core.exceptions import AuthenticationError, DataExpiredError


class AuthService:
    """Service for handling Telegram WebApp authentication."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.bot_token = settings.bot_token
        self.max_age = settings.init_data_max_age

    def validate_init_data(self, init_data: str) -> dict[str, Any]:
        """
        Validate Telegram WebApp initData.
        Returns parsed data if valid, raises AuthenticationError otherwise.
        """
        if not self.bot_token:
            raise AuthenticationError("BOT_TOKEN not configured")

        data = parse_qs(init_data)

        if "hash" not in data:
            raise AuthenticationError("Missing hash in initData")

        received_hash = data.pop("hash")[0]

        # Create data check string
        data_check_string = "\n".join(f"{k}={v[0]}" for k, v in sorted(data.items()))

        # Calculate expected hash
        secret_key = hmac.new(
            b"WebAppData", self.bot_token.encode(), hashlib.sha256
        ).digest()

        calculated_hash = hmac.new(
            secret_key, data_check_string.encode(), hashlib.sha256
        ).hexdigest()

        if calculated_hash != received_hash:
            raise AuthenticationError("Invalid hash")

        # Check expiration
        auth_date = int(data.get("auth_date", [0])[0])
        current_time = time.time()
        age = current_time - auth_date

        if age > self.max_age:
            raise DataExpiredError(f"Data expired (age: {int(age)}s)")

        if auth_date > current_time + 60:
            print(
                f"Warning: auth_date is in the future (clock skew: {int(auth_date - current_time)}s)"
            )

        # Parse values (JSON where applicable)
        parsed: dict[str, Any] = {}
        for k, v in data.items():
            try:
                parsed[k] = json.loads(v[0])
            except (json.JSONDecodeError, IndexError):
                parsed[k] = v[0]

        return parsed

    def extract_user_id(self, parsed_data: dict[str, Any]) -> int:
        """Extract user ID from parsed initData."""
        user = parsed_data.get("user", {})
        if isinstance(user, dict) and "id" in user:
            return user["id"]
        raise AuthenticationError("User ID not found in initData")
