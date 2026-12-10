from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "CreditIQ"
    app_env: str = "development"
    app_version: str = "1.0.0"
    debug: bool = False

    backend_port: int = 8010
    database_url: str = Field(
        default=f"sqlite:///{(ROOT_DIR / 'backend' / 'creditiq_local.db').as_posix()}"
    )
    redis_url: str = "redis://localhost:6380/0"

    jwt_secret_key: str = "dev-only-insecure-secret-change-in-production-32chars"
    jwt_refresh_secret_key: str = "dev-only-insecure-refresh-change-in-production-32"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    cors_origins: str = "http://localhost:5180,http://127.0.0.1:5180"

    ml_artifacts_dir: str = str(ROOT_DIR / "ml" / "artifacts")
    upload_max_size_mb: int = 5
    data_retention_days: int = 365

    rate_limit_requests: int = 120
    rate_limit_window_seconds: int = 60

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def artifacts_path(self) -> Path:
        p = Path(self.ml_artifacts_dir)
        if not p.is_absolute():
            p = (ROOT_DIR / "backend" / p).resolve()
        return p


@lru_cache
def get_settings() -> Settings:
    return Settings()
