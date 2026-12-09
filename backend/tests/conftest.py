"""Test setup: a fresh SQLite database built by the real Alembic migrations."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

_DB_DIR = tempfile.mkdtemp(prefix="lisan-test-")
# Set TEST_DATABASE_URL to run the suite against PostgreSQL (CI does).
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{_DB_DIR}/test.db"
os.environ["ENVIRONMENT"] = "test"
os.environ["EMAIL_BACKEND"] = "console"
os.environ["UPLOAD_DIR"] = f"{_DB_DIR}/uploads"
for key in ("GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY", "OPENAI_API_KEY"):
    os.environ.pop(key, None)

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import delete  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.core.rate_limit import limiter  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base  # noqa: E402
from app.models.ai import AIProviderConfig  # noqa: E402
from app.models.school import Curriculum, Grade, Subject  # noqa: E402
from app.models.rbac import Permission, Role, RolePermission  # noqa: E402
from app.services.mailer import OUTBOX  # noqa: E402

BACKEND = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session", autouse=True)
def _migrate():
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    command.upgrade(cfg, "head")
    yield


@pytest.fixture(autouse=True)
def _clean_db():
    """Empty every table except seeded catalogues (RBAC, AI providers, curriculum shell) between tests."""
    yield
    keep = {Role.__tablename__, Permission.__tablename__, RolePermission.__tablename__, AIProviderConfig.__tablename__,
            Curriculum.__tablename__, Grade.__tablename__, Subject.__tablename__, "plans"}
    with SessionLocal() as db:
        for table in reversed(Base.metadata.sorted_tables):
            if table.name not in keep:
                db.execute(delete(table))
        db.commit()
    limiter.reset()
    OUTBOX.clear()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def make_client() -> TestClient:
    return TestClient(app)


PASSWORD = "learn-arabic-2026"


ADULT_DOB = "1995-05-01"


def signup(client: TestClient, email: str = "selam@example.com", role: str = "student", name: str = "Selam Ahmed", dob: str = ADULT_DOB, **extra) -> dict:
    body = {"full_name": name, "email": email, "password": PASSWORD, "role": role, "date_of_birth": dob, **extra}
    r = client.post("/api/v1/auth/signup", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def csrf(client: TestClient) -> dict[str, str]:
    return {"X-CSRF-Token": client.cookies.get("lisan_csrf")}


def last_email_token(kind: str | None = None) -> str:
    """Token from the newest email (optionally the newest whose link path contains `kind`)."""
    mails = [m for m in OUTBOX if kind is None or f"/{kind}?token=" in m["text"]]
    return mails[-1]["text"].split("token=")[1].split()[0]


def verify(client: TestClient) -> None:
    r = client.post("/api/v1/auth/verify-email", json={"token": last_email_token("verify-email")})
    assert r.status_code == 204, r.text
