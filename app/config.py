"""
Application configuration using Pydantic Settings.
Loads from environment variables with type validation.
"""

from functools import lru_cache
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Required settings
    bot_token: str
    database_url: str

    # Webhook settings (for Telegram bot)
    webhook_path: str = "/webhook"
    webhook_secret: str = "your-secret-token"
    railway_public_domain: Optional[str] = None

    # Bot settings
    bot_link: str = "https://t.me/your_bot"
    channel_id: str = "-1001234567890"
    admin_id: int = 0
    welcome_bonus: int = 0
    invite_bonus: int = 0
    reward_amount: int = 25000
    loto_reward_per_hit: int = 5000

    # WebApp URL
    webapp_url: str = "https://tele-web-app-production-81db.up.railway.app"
    
    # XSMB Results API
    result_url_v2: str = "https://your-api.com/results"

    # Admin
    admin_token: str = "admin123"
    admin_dashboard_url: str = ""

    # Optional settings with defaults
    sub_channel_id: int = -1001783558982
    app_secure_hash: str = "7kvhJ8lE03UyvH9vvXiG2k90em4UcPrB"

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

    @property
    def webhook_url(self) -> Optional[str]:
        """Full webhook URL for Telegram bot."""
        if self.railway_public_domain:
            domain = self.railway_public_domain
            if not domain.startswith("https://"):
                domain = f"https://{domain}"
            return f"{domain}{self.webhook_path}"
        return None


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
