"""
Application configuration using Pydantic Settings.
Loads from environment variables with type validation.
"""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict
import os


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Required settings
    bot_token: str = os.getenv("BOT_TOKEN", "")
    database_url: str = os.getenv("DATABASE_URL", "")
    redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")

    # Optional settings with defaults
    sub_channel_id: int = -1001783558982
    channel_id: int = -1001726641077
    app_secure_hash: str = "7kvhJ8lE03UyvH9vvXiG2k90em4UcPrB"
    monetag_secret: str = os.getenv("MONETAG_SECRET", "")
    monetag_reward_coins: int = 500

    # Server settings
    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = False

    # Auth settings
    init_data_max_age: int = 86400  # 24 hours

    # Rate limiting
    telegram_rate_limit: int = 25  # concurrent requests to Telegram API

    @property
    def telegram_api_url(self) -> str:
        """Telegram Bot API base URL."""
        return f"https://api.telegram.org/bot{self.bot_token}"

    @property
    def database_url_async(self) -> str:
        """Database URL formatted for asyncpg (postgresql://)."""
        url = self.database_url.strip()
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql://", 1)
        return url


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
