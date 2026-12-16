"""Application configuration via environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "MotoGear Finder"
    app_env: str = "development"
    debug: bool = True
    api_prefix: str = "/api/v1"

    database_url: str = f"sqlite:///{(DATA_DIR / 'motogear.db').as_posix()}"

    # Admin auth (change in production)
    admin_username: str = "admin"
    admin_password: str = "changeme"
    admin_secret_key: str = "dev-secret-change-me-in-production"
    admin_token_expire_minutes: int = 480

    # CORS
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Collection
    # Browser-like UA: many shops soft-block custom crawler strings on public pages.
    # Does not bypass Cloudflare/CAPTCHA challenges.
    collection_user_agent: str = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    )
    collection_request_timeout: float = 20.0
    collection_default_delay_seconds: float = 2.0
    collection_max_pages_per_job: int = 50

    # Currency
    exchange_rate_url: str = "https://api.frankfurter.dev/v1/latest"
    exchange_rate_cache_hours: int = 12

    # Matching
    match_auto_merge_threshold: float = 0.92
    match_review_threshold: float = 0.75

    # Affiliates — leave empty until you join programs; wrapping is a no-op then.
    affiliate_enabled: bool = True
    affiliate_amazon_tag: str = ""
    affiliate_ebay_campaign_id: str = ""
    # JSON map of retailer slug -> template with {url} or {encoded_url}
    # Example: {"sportsbikeshop":"https://www.awin1.com/cread.php?awinmid=1&awinaffid=2&ued={encoded_url}"}
    affiliate_link_templates: str = ""
    affiliate_disclosure_text: str = (
        "MotoGear Finder may earn a commission when you buy through links on this site, "
        "at no extra cost to you."
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
