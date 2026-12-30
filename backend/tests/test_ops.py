"""Launch operations: request log, background job records, the pre-launch check, and backup + restore."""
from __future__ import annotations

import logging
import os
import shutil
import subprocess
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import sessionmaker

from app.core.config import Settings
from app.core.db import SessionLocal
from app.models.base import utcnow
from app.models.ops import JobRun
from app.models.rbac import Role, UserRole
from app.models.user import User
from app.ops import jobs, preflight
from app.rbac.permissions import sync_rbac
from tests.conftest import make_client, signup, verify

BACKEND = Path(__file__).resolve().parents[1]


class Lines(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.lines: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.lines.append(record.getMessage())


@pytest.fixture
def request_lines():
    h = Lines()
    logger = logging.getLogger("lisan.request")
    logger.addHandler(h)
    yield h.lines
    logger.removeHandler(h)


def test_every_request_gets_an_id_and_one_log_line_without_query_or_body(request_lines):
    c = make_client()
    r = c.get("/api/v1/notices?limit=5&secret=abc")
    rid = r.headers["x-request-id"]
    assert len(rid) == 16
    line = next(l for l in request_lines if rid in l)
    assert "GET /api/v1/notices 401" in line and "secret" not in line and "limit" not in line
    # A caller's own safe ID is kept (so a support request can be matched); an unsafe one is replaced.
    assert c.get("/api/v1/health", headers={"X-Request-ID": "app-1234-abcd"}).headers["x-request-id"] == "app-1234-abcd"
    assert c.get("/api/v1/health", headers={"X-Request-ID": "bad id\n"}).headers["x-request-id"] != "bad id\n"
    assert not any("/api/v1/health" in l for l in request_lines)  # health checks are not logged
    c.post("/api/v1/auth/login", json={"login": "x@example.com", "password": "my-secret-password", "client": "web"})
    assert not any("my-secret-password" in l for l in request_lines)


def test_job_runs_are_recorded_and_late_or_failing_jobs_are_reported():
    with SessionLocal() as db:
        assert {j["name"]: j["state"] for j in jobs.job_status(db)} == {"reminders": "never ran", "weekly": "never ran", "lesson_reminders": "never ran"}
    with jobs.track("reminders") as run:
        run.count = 3
    with pytest.raises(ZeroDivisionError):
        with jobs.track("weekly"):
            1 / 0  # noqa: B018
    with SessionLocal() as db:
        status = {j["name"]: j for j in jobs.job_status(db)}
        assert status["reminders"]["state"] == "ok" and status["reminders"]["sent"] == 3
        assert status["weekly"]["state"] == "last run failed (ZeroDivisionError)"
        assert jobs.job_status(db, now=utcnow() + timedelta(hours=3))[0]["state"] == "late"


def test_only_the_newest_runs_are_kept(monkeypatch):
    monkeypatch.setattr(jobs, "KEEP", 3)
    for _ in range(5):
        with jobs.track("reminders"):
            pass
    with SessionLocal() as db:
        assert len(db.scalars(select(JobRun)).all()) == 3


def test_the_reminder_job_records_its_run():
    from app.reports import reminders

    assert reminders.main([]) == 0
    with SessionLocal() as db:
        run = db.scalars(select(JobRun).where(JobRun.name == "reminders")).one()
        assert run.ok and run.count == 0


def _production(**extra) -> Settings:
    base = dict(environment="production", database_url="postgresql://x/y", email_backend="resend", resend_api_key="k",
                secret_key="s" * 40, web_base_url="https://lisan.example.org", api_base_url="https://api.lisan.example.org",
                email_from="Lisan <hello@lisan.et>", upload_dir=os.environ["UPLOAD_DIR"])
    return Settings(**{**base, **extra})


def levels(checks) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for c in checks:
        out.setdefault(c.name, []).append(c.level)
    return out


def test_preflight_names_what_must_be_fixed_before_launch():
    with SessionLocal() as db:
        dev = levels(preflight.run_checks(db, Settings(environment="development"), "staging"))
        assert dev["Environment"] == ["FAIL"] and "FAIL" in dev["Addresses"] and dev["Email"] == ["WARN"]  # staging may log emails until Resend is set up
        assert dev["Admin"] == ["FAIL"]  # no super admin yet
        assert dev["Database changes"] == ["PASS"]
        # Staging must never hold the live payment key; production with a test key only warns.
        live = "CHASECK-" + "x" * 20
        assert levels(preflight.run_checks(db, _production(chapa_secret_key=live, chapa_webhook_secret="w"), "staging"))["Payments"] == ["FAIL"]
        test = "CHASECK_TEST-" + "x" * 20
        assert levels(preflight.run_checks(db, _production(chapa_secret_key=test, chapa_webhook_secret="w"), "production"))["Payments"] == ["WARN"]
        assert levels(preflight.run_checks(db, _production(chapa_secret_key=test, chapa_webhook_secret="w"), "staging"))["Payments"] == ["PASS"]
        prod = levels(preflight.run_checks(db, _production(), "production"))
        assert prod["Environment"] == ["PASS"] and prod["Addresses"] == ["PASS"] and prod["Uploads"] == ["PASS"]
        assert levels(preflight.run_checks(db, _production(upload_dir="./uploads"), "production"))["Uploads"] == ["WARN"]
        assert levels(preflight.run_checks(db, _production(rate_limit_redis_url="redis://localhost:1/0"), "production"))["Shared limits"] == ["FAIL"]


def test_preflight_admin_check_needs_2_step(monkeypatch):
    c = make_client()
    signup(c, "boss@example.com", name="Boss")
    verify(c)
    with SessionLocal() as db:
        sync_rbac(db)
        boss = db.scalar(select(User).where(User.email == "boss@example.com"))
        db.add(UserRole(user_id=boss.id, role_id=db.scalar(select(Role.id).where(Role.key == "super_admin"))))
        db.commit()
        assert levels(preflight.run_checks(db, _production(), "production"))["Admin"] == ["FAIL"]
        boss.mfa_enabled_at = utcnow()
        db.commit()
        assert levels(preflight.run_checks(db, _production(), "production"))["Admin"] == ["PASS"]


def test_preflight_exit_code(capsys):
    assert preflight.main(["--stage", "staging"]) == 1  # the test settings are not production
    out = capsys.readouterr().out
    assert "FAIL  Environment" in out and "to fix" in out


@pytest.mark.skipif(not (os.environ.get("TEST_DATABASE_URL", "").startswith("postgresql") and shutil.which("pg_dump")),
                    reason="needs PostgreSQL and pg_dump")
def test_backup_and_restore_drill(tmp_path):
    c = make_client()
    signup(c, "backedup@example.com", name="Backed Up")
    url = os.environ["TEST_DATABASE_URL"]
    env = {**os.environ, "DATABASE_URL": url, "BACKUP_DIR": str(tmp_path), "BACKUP_KEEP": "2"}
    for _ in range(3):
        subprocess.run(["bash", str(BACKEND / "ops/backup_db.sh")], env=env, check=True, capture_output=True)
    dumps = sorted(tmp_path.glob("lisan-*.dump"))
    assert len(dumps) <= 2 and all(Path(f"{d}.sha256").exists() for d in dumps)
    assert oct(dumps[-1].stat().st_mode)[-3:] == "600"

    admin = create_engine(url, isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text("DROP DATABASE IF EXISTS lisan_restore_test"))
        conn.execute(text("CREATE DATABASE lisan_restore_test"))
    target = url.rsplit("/", 1)[0] + "/lisan_restore_test"
    try:
        # Refuses the live database.
        bad = subprocess.run(["bash", str(BACKEND / "ops/restore_drill.sh"), str(dumps[-1])], env={**env, "RESTORE_URL": url}, capture_output=True, text=True)
        assert bad.returncode != 0
        r = subprocess.run(["bash", str(BACKEND / "ops/restore_drill.sh"), str(dumps[-1])], env={**env, "RESTORE_URL": target}, capture_output=True, text=True, check=True)
        assert "Restored in" in r.stdout and "users" in r.stdout
        restored = sessionmaker(bind=create_engine(target))()
        assert restored.scalar(select(User.email).where(User.email == "backedup@example.com")) == "backedup@example.com"
        restored.close()
        restored.get_bind().dispose()
        # A second restore into the same (now full) database is refused.
        again = subprocess.run(["bash", str(BACKEND / "ops/restore_drill.sh"), str(dumps[-1])], env={**env, "RESTORE_URL": target}, capture_output=True, text=True)
        assert again.returncode != 0 and "not empty" in again.stderr
    finally:
        with admin.connect() as conn:
            conn.execute(text("DROP DATABASE IF EXISTS lisan_restore_test"))
        admin.dispose()


def test_admin_system_shows_the_checks_and_jobs_to_platform_admins_only():
    from tests.test_school import user
    from tests.test_siltigna import staff

    student = user("nosystem@example.com")
    assert student.get("/api/v1/admin/system").status_code == 403
    finance = staff("money@example.com", "finance_admin")
    assert finance.get("/api/v1/admin/system").status_code == 403
    with jobs.track("reminders") as run:
        run.count = 2
    admin = staff("ops@example.com", "platform_admin")
    r = admin.get("/api/v1/admin/system")
    assert r.status_code == 200
    body = r.json()
    assert body["stage"] == "production" and body["database_version"] == body["code_version"]
    levels_in_order = [c["level"] for c in body["checks"]]
    assert levels_in_order == sorted(levels_in_order, key=["FAIL", "WARN", "PASS"].index)  # problems first
    env = next(c for c in body["checks"] if c["name"] == "Environment")
    assert env == {"level": "FAIL", "name": "Environment", "text": "ENVIRONMENT is {value}; staging and production must use ENVIRONMENT=production", "params": {"value": "test"}}
    assert {j["name"]: j["state"] for j in body["jobs"]} == {"reminders": "ok", "weekly": "never ran", "lesson_reminders": "never ran"}
    assert sum(body["summary"].values()) == len(body["checks"])
    from app.core.config import get_settings

    assert get_settings().secret_key.get_secret_value() not in r.text


def test_website_translates_every_system_check_text():
    """Every name and text template in preflight.py is listed in components/screens/admin-system.tsx (SYSTEM_TEXTS)."""
    import re

    src = (BACKEND / "app/ops/preflight.py").read_text()
    templates = set(re.findall(r'_c\((?:PASS|WARN|FAIL), (?:"[^"]*"|name), "([^"]+)"', src))
    templates |= set(re.findall(r'_c\((?:PASS|WARN|FAIL), "([^"]+)"', src))
    templates |= set(re.findall(r'"(Chapa (?:test|live) key set)"', src))
    templates |= set(preflight.JOB_NAMES.values())
    web = (BACKEND.parent / "components/screens/admin-system.tsx").read_text()
    block = web[web.index("SYSTEM_TEXTS"):web.index("]", web.index("SYSTEM_TEXTS"))]
    listed = {json_str for json_str in re.findall(r'"((?:[^"\\]|\\.)*)"', block)}
    assert templates - listed == set(), f"add to SYSTEM_TEXTS: {sorted(templates - listed)}"


def test_staging_may_run_with_emails_in_the_log_but_production_may_not():
    from app.core.config import Settings

    base = dict(environment="production", database_url="postgresql://x/y", email_backend="console", secret_key="s" * 40)
    Settings(**base, deployment_stage="staging").validate_for_production()  # no Resend key yet: emails go to the log
    import pytest

    with pytest.raises(RuntimeError, match="EMAIL_BACKEND=console"):
        Settings(**base, deployment_stage="production").validate_for_production()
