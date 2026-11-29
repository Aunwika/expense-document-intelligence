import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("EXTRACTOR", "mock")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path / "storage"))
    monkeypatch.setenv("JWT_SECRET", "test-secret-test-secret-test-secret-123")
    monkeypatch.setenv("COMPANY_NAME", "")
    monkeypatch.setenv("RECEIPT_MAX_AGE_DAYS", "3650")  # sample receipts are from 2024–2025 (same as the demo setting)
    from app.core import config, db
    from app import services
    config.reset_settings_cache()
    db.reset_engine()
    services.reset_extractor()
    from fastapi.testclient import TestClient
    from app.main import app
    with TestClient(app) as c:
        yield c
    db.reset_engine()


def login(client, username, password="demo1234"):
    r = client.post("/api/auth/login", data={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


DATASET = ROOT / "dataset"


FIXTURES = Path(__file__).resolve().parent / "fixtures"
# public, fictional receipts (dataset/real/public_images) + one digital PDF fixture
ALIASES = {"D001_valid": "B39_orig", "D002_valid": "B40_orig", "D034_valid_blurry": "B39_motion",
           "D041_valid_dark": "B39_dark", "D004_valid_clean_photo": "B35_orig", "D019_valid_digital_pdf": "EP_001"}


def sample(name_part: str) -> Path:
    key = ALIASES.get(name_part, name_part)
    for folder in (DATASET / "real" / "public_images", FIXTURES):
        for p in sorted(folder.iterdir()):
            if p.stem == key or p.stem.startswith(key):
                return p
    raise FileNotFoundError(name_part)
