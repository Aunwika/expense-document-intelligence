"""Application settings, loaded from environment / .env (see .env.example)."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(ROOT_DIR / ".env"), extra="ignore")

    extractor: str = "ollama"  # ollama (free, local) | tesseract (baseline) | mock (UI dev only)
    ollama_model: str = "qwen3.5:4b"
    ollama_url: str = "http://127.0.0.1:11434"

    jwt_secret: str = "dev-only-secret-change-me-in-production-please"
    jwt_expire_minutes: int = 60 * 12
    database_url: str = f"sqlite:///{ROOT_DIR / 'storage' / 'app.db'}"
    storage_dir: str = str(ROOT_DIR / "storage")
    max_upload_mb: int = 10

    company_tax_id: str = "0105560000018"
    company_name: str = ""
    company_address: str = ""
    company_province: str = ""
    company_name_en: str = ""
    receipt_max_age_days: int = 90  # policy: submit a receipt within N days (older → REVIEW)

    @property
    def storage_path(self) -> Path:
        p = Path(self.storage_dir)
        if not p.is_absolute():
            p = ROOT_DIR / p
        p.mkdir(parents=True, exist_ok=True)
        return p


@lru_cache
def get_settings() -> Settings:
    return Settings()


def reset_settings_cache() -> None:
    get_settings.cache_clear()


# Allow tests to point to a temp DB without .env
if os.environ.get("EDI_TESTING"):
    reset_settings_cache()
