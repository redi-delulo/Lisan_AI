"""Pre-launch check: run it in the backend shell of staging or production before going live, and after big changes.

    python -m app.ops.preflight --stage staging
    python -m app.ops.preflight --stage production

Each line is PASS, WARN (works, but needs a decision or is not set up yet) or FAIL (must be fixed before real users).
Exit code 1 when anything FAILs. It changes nothing and never prints secrets.
"""
from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings

PASS, WARN, FAIL = "PASS", "WARN", "FAIL"


@dataclass
class Check:
    level: str
    name: str
    message: str


def _config(s: Settings, stage: str) -> list[Check]:
    out: list[Check] = []
    if s.environment != "production":
        out.append(Check(FAIL, "Environment", f"ENVIRONMENT is {s.environment}; staging and production must use ENVIRONMENT=production"))
    else:
        try:
            s.validate_for_production()
            out.append(Check(PASS, "Environment", "production settings are safe"))
        except RuntimeError as e:
            out.append(Check(FAIL, "Environment", str(e).replace("Unsafe production configuration: ", "")))
    for name, url in (("WEB_BASE_URL", s.web_base_url), ("API_BASE_URL", s.api_base_url)):
        if not url.startswith("https://"):
            out.append(Check(FAIL, "Addresses", f"{name} must be the public https address (now {url})"))
    if all(u.startswith("https://") for u in (s.web_base_url, s.api_base_url)):
        out.append(Check(PASS, "Addresses", f"web {s.web_base_url}, API {s.api_base_url}"))
    if "example.com" in s.email_from:
        out.append(Check(FAIL, "Email", "EMAIL_FROM is still the example address; use your verified sending address"))
    elif s.email_backend == "resend":
        out.append(Check(PASS, "Email", f"Resend, from {s.email_from}"))
    key = s.chapa_secret_key.get_secret_value() if s.chapa_secret_key else ""
    test_key = key.startswith("CHASECK_TEST-")
    if not key:
        out.append(Check(WARN, "Payments", "no Chapa key: paid plans and paid lessons are off"))
    elif stage == "staging" and not test_key:
        out.append(Check(FAIL, "Payments", "staging must use a Chapa TEST key (CHASECK_TEST-...), never the live key"))
    elif stage == "production" and test_key:
        out.append(Check(WARN, "Payments", "production uses a Chapa TEST key: no real money will be taken"))
    else:
        out.append(Check(PASS, "Payments", f"Chapa {'test' if test_key else 'live'} key set"))
    from app.services import push

    out.append(Check(PASS, "Phone notifications", "Firebase is set up") if push.available()
               else Check(WARN, "Phone notifications", "off: FCM_SERVICE_ACCOUNT_JSON not set (see docs/PUSH_NOTIFICATIONS.md)"))
    if s.rate_limit_redis_url:
        try:
            import redis

            redis.Redis.from_url(s.rate_limit_redis_url, socket_timeout=3).ping()
            out.append(Check(PASS, "Shared limits", "Redis answers"))
        except Exception as e:  # noqa: BLE001
            out.append(Check(FAIL, "Shared limits", f"RATE_LIMIT_REDIS_URL is set but Redis does not answer ({type(e).__name__})"))
    else:
        out.append(Check(WARN, "Shared limits", "no Redis: run only ONE backend server (limits are per server)"))
    out.append(_uploads(s))
    out.append(Check(PASS, "Recordings", "ffmpeg found") if shutil.which("ffmpeg")
               else Check(WARN, "Recordings", "ffmpeg not found: Siltigna pronunciation recordings can't be added"))
    if s.require_malware_scan and s.clamav_host:
        out.append(Check(PASS, "Malware scan", f"required, ClamAV at {s.clamav_host}"))
    else:
        out.append(Check(WARN, "Malware scan", "uploads are not scanned (set CLAMAV_HOST and REQUIRE_MALWARE_SCAN=true)"))
    if s.trusted_proxy_hops == 0:
        out.append(Check(WARN, "Visitor addresses", "TRUSTED_PROXY_HOPS is 0: after the first deploy check sign-in IPs in Admin → Audit log"))
    else:
        out.append(Check(PASS, "Visitor addresses", f"TRUSTED_PROXY_HOPS={s.trusted_proxy_hops} (confirm IPs in Admin → Audit log)"))
    return out


def _uploads(s: Settings) -> Check:
    path = Path(s.upload_dir)
    if not path.is_absolute():
        return Check(WARN, "Uploads", f"UPLOAD_DIR is {s.upload_dir}: use a mounted volume (for example /data/uploads) or files are lost on redeploy")
    try:
        path.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path):
            pass
    except OSError as e:
        return Check(FAIL, "Uploads", f"cannot write to {path} ({type(e).__name__})")
    return Check(PASS, "Uploads", f"{path} is writable")


def _database(db: Session) -> list[Check]:
    out: list[Check] = []
    try:
        db.execute(text("SELECT 1"))
    except Exception as e:  # noqa: BLE001
        return [Check(FAIL, "Database", f"does not answer ({type(e).__name__})")]
    dialect = db.get_bind().dialect.name
    out.append(Check(PASS, "Database", "PostgreSQL answers") if dialect == "postgresql" else Check(FAIL, "Database type", f"{dialect}, not PostgreSQL"))
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    root = Path(__file__).resolve().parents[2]
    cfg = Config(str(root / "alembic.ini"))
    cfg.set_main_option("script_location", str(root / "alembic"))
    head = ScriptDirectory.from_config(cfg).get_current_head()
    try:
        current = db.execute(text("SELECT version_num FROM alembic_version")).scalar()
    except Exception:  # noqa: BLE001
        db.rollback()
        current = None
    out.append(Check(PASS, "Database changes", f"up to date ({head})") if current == head
               else Check(FAIL, "Database changes", f"database is at {current}, code needs {head}: run alembic upgrade head"))
    return out


def _accounts_and_ai(db: Session) -> list[Check]:
    from app.ai.registry import DbProviderSelector
    from app.models.rbac import Role, UserRole
    from app.models.user import User

    out: list[Check] = []
    admins = db.scalars(select(User).join(UserRole, UserRole.user_id == User.id).join(Role, Role.id == UserRole.role_id)
                        .where(Role.key == "super_admin", User.is_active.is_(True))).all()
    if not admins:
        out.append(Check(FAIL, "Admin", "no super admin: python -m app.cli create-superadmin --email ... --name ..."))
    elif not any(a.mfa_enabled_at for a in admins):
        out.append(Check(FAIL, "Admin", "no super admin has 2-step verification on (admin tools stay locked)"))
    else:
        out.append(Check(PASS, "Admin", f"{len(admins)} super admin(s), 2-step on"))
    selector = DbProviderSelector()
    adults = selector.select(db, minor=False, workload="tutor_chat")
    minors = selector.select(db, minor=True, workload="tutor_chat")
    out.append(Check(PASS, "AI tutor", f"{len(adults)} provider(s) for adults") if adults
               else Check(WARN, "AI tutor", "no AI provider on: the AI tutor shows 'unavailable' (Admin → AI providers)"))
    out.append(Check(PASS, "AI tutor (under 18)", f"{len(minors)} provider(s) approved for children") if minors
               else Check(WARN, "AI tutor (under 18)", "no provider allowed for under-18s: children see 'not available yet'"))
    return out


def _jobs(db: Session) -> list[Check]:
    from app.ops.jobs import job_status

    out = []
    for j in job_status(db):
        label = {"reminders": "Study reminders job (hourly)", "weekly": "Weekly report job (Mondays)"}[j["name"]]
        if j["state"] == "ok":
            out.append(Check(PASS, label, f"last success {j['last_success']}"))
        else:
            out.append(Check(WARN, label, f"{j['state']}: check the cron service (docs/DEPLOYMENT.md)"))
    return out


def run_checks(db: Session, settings: Settings, stage: str) -> list[Check]:
    checks = _config(settings, stage)
    db_checks = _database(db)
    checks += db_checks
    if not any(c.level == FAIL and c.name == "Database" for c in db_checks):  # only when it does not answer
        checks += _accounts_and_ai(db) + _jobs(db)
    return checks


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--stage", choices=["staging", "production"], required=True)
    args = parser.parse_args(argv)
    from app.core.db import SessionLocal

    with SessionLocal() as db:
        checks = run_checks(db, get_settings(), args.stage)
    width = max(len(c.name) for c in checks)
    for c in checks:
        print(f"{c.level}  {c.name.ljust(width)}  {c.message}")
    fails, warns = sum(c.level == FAIL for c in checks), sum(c.level == WARN for c in checks)
    print(f"\n{args.stage}: {fails} to fix, {warns} warning(s), {sum(c.level == PASS for c in checks)} fine.")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
