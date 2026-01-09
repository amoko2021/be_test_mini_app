"""Configuration management using Pydantic settings."""

from typing import Literal

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings with environment variable support."""

    # App
    app_name: str = "Telegram Mini App"
    app_version: str = "2.0.0"
    app_env: Literal["development", "staging", "production"] = "development"
    debug: bool = False

    # Server
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    # Database
    database_url: str
    db_min_size: int = 10
    db_max_size: int = 50
    db_max_queries: int = 50000
    db_max_inactive_connection_lifetime: int = 300
    db_timeout: int = 60
    db_command_timeout: int = 60

    # Redis
    redis_url: str
    redis_db: int = 0
    redis_timeout: int = 10

    # Telegram
    bot_token: str
    sub_channel_id: int
    app_secure_hash: str

    # Cache TTL (in seconds)
    cache_ttl_user: int = 300  # 5 minutes
    cache_ttl_prediction: int = 86400  # 24 hours
    cache_ttl_bank_account: int = 600  # 10 minutes
    cache_ttl_withdraw_history: int = 60  # 1 minute

    # Rate Limiting
    rate_limit_enabled: bool = True
    rate_limit_default: str = "100/minute"
    rate_limit_auth: str = "20/minute"
    rate_limit_withdraw: str = "5/minute"
    rate_limit_prediction: str = "10/minute"

    # Logging
    log_level: str = "INFO"
    log_format: Literal["json", "plain"] = "plain"

    # Telegram API
    telegram_api_base: str = "https://api.telegram.org"
    telegram_send_sem_size: int = 25  # Semaphore for concurrent sends
    telegram_send_delay: float = 0.04  # Delay between messages (ms)

    # Timeouts
    request_timeout: int = 30
    telegram_timeout: int = 10

    # Auth
    auth_max_age: int = 86400  # 24 hours for init data validity

    class Config:
        """Pydantic config."""

        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False

    def get_database_url_for_railway(self) -> str:
        """Convert postgres:// to postgresql:// for Railway compatibility."""
        url = self.database_url
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql://", 1)
        return url.strip()

    # Backwards-compatibility properties for older codepaths that expect
    # `server_host` / `server_port` attributes (used in main_refactored.py
    # and src/api/app.py).
    @property
    def server_host(self) -> str:
        return self.api_host

    @property
    def server_port(self) -> int:
        return self.api_port


# Create settings instance
settings = Settings()
