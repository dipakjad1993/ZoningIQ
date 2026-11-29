from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    app_name: str = "ZoningIQ"
    version: str = "1.0.0"
    database_url: str = f"sqlite:///{ROOT / 'app' / 'data' / 'zoningiq.db'}"
    census_geocoder_url: str = (
        "https://geocoding.geo.census.gov/geocoder/geographies/onelineaddress"
    )
    census_benchmark: str = "Public_AR_Current"
    census_vintage: str = "Current_Current"
    request_timeout_s: float = 8.0
    geocode_enabled: bool = True
    seed_on_startup: bool = True
    model_config = SettingsConfigDict(
        env_prefix="ZONINGIQ_", env_file=str(ROOT / ".env"), extra="ignore"
    )


settings = Settings()
