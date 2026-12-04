"""Shared fixtures. Environment is pinned BEFORE the app is imported."""
from __future__ import annotations

import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
TEST_DB = BACKEND_DIR / "test_investos.db"

os.environ["APP_ENV"] = "test"
os.environ["APP_MODE"] = "demo"
os.environ["INVESTOS_MODE"] = ""  # tests exercise the individual flags, not the master switch
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["CELERY_TASK_ALWAYS_EAGER"] = "true"
os.environ["SECRET_KEY"] = "test-secret-key-for-pytest-only-0123456789"
os.environ["ENCRYPTION_KEY"] = ""
os.environ["EMAIL_BACKEND"] = "console"
os.environ["AI_DEFAULT_PROVIDER"] = "local"
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["OPENAI_API_KEY"] = ""
os.environ["GEMINI_API_KEY"] = ""

for _suffix in ("", "-wal", "-shm"):
    p = Path(str(TEST_DB) + _suffix)
    if p.exists():
        p.unlink()

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.database import Base, SessionLocal, engine  # noqa: E402
import app.models  # noqa: E402,F401

DEMO_EMAIL = "demo@investos.app"
DEMO_PASSWORD = "Demo@12345"


@pytest.fixture(scope="session", autouse=True)
def _schema():
    Base.metadata.create_all(bind=engine)
    yield
    engine.dispose()
    for suffix in ("", "-wal", "-shm"):
        p = Path(str(TEST_DB) + suffix)
        if p.exists():
            try:
                p.unlink()
            except OSError:
                pass


@pytest.fixture(scope="session")
def seeded(_schema):
    from app.demo.seed import run

    run(if_empty=True)
    return True


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    from app.core import rate_limit

    rate_limit._local.clear()
    yield
    rate_limit._local.clear()


@pytest.fixture
def db():
    s = SessionLocal()
    try:
        yield s
    finally:
        s.close()


@pytest.fixture
def client():
    from app.main import app

    with TestClient(app) as c:
        yield c


def login(client: TestClient, email: str = DEMO_EMAIL, password: str = DEMO_PASSWORD) -> TestClient:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    client.headers["X-CSRF-Token"] = r.json()["csrf_token"]
    return client


@pytest.fixture
def auth_client(client, seeded):
    return login(client)
