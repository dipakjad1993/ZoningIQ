from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    app_name: str = "ZoningIQ"
    version: str = "2.0.0"
    database_url: str = f"sqlite:///{ROOT / 'app' / 'data' / 'zoningiq.db'}"
    census_geocoder_url: str = "https://geocoding.geo.census.gov/geocoder/geographies/onelineaddress"
    census_benchmark: str = "Public_AR_Current"
    census_vintage: str = "Current_Current"
    request_timeout_s: float = 8.0
    geocode_enabled: bool = True
    geocode_cache_ttl_s: int = 86400
    seed_on_startup: bool = True
    require_api_key: bool = False
    rate_limit_per_minute: int = 60
    max_request_bytes: int = 1000000
    law_freshness_max_age_days: int = 30
    cors_origins: str = "*"
    model_config = SettingsConfigDict(env_prefix="ZONINGIQ_", env_file=str(ROOT / ".env"), extra="ignore")

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


settings = Settings()
