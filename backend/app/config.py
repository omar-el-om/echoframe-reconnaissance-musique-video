"""Configuration lue dans les variables d'environnement (préfixe EF_)."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="EF_", env_file=".env", extra="ignore")

    database_url: str = "postgresql://echoframe:echoframe@localhost:5432/echoframe"
    redis_url: str = "redis://localhost:6379/0"
    # Clé exigée pour modifier le catalogue. Vide = modification désactivée.
    admin_api_key: str = ""

    upload_dir: Path = Path("/tmp/echoframe-uploads")
    max_query_mb: int = 40
    max_catalog_mb: int = 300
    max_query_seconds: float = 20.0
    max_catalog_seconds: float = 900.0

    job_ttl_s: int = 3600
    job_max_attempts: int = 3
    rate_limit_per_minute: int = 30
    cors_origins: list[str] = ["http://localhost:8081"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
