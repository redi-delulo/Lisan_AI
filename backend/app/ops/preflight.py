"""Pre-launch check: run it in the backend shell of staging or production before going live, and after big changes.

    python -m app.ops.preflight --stage staging
    python -m app.ops.preflight --stage production      (default: DEPLOYMENT_STAGE)

Each line is PASS, WARN (works, but needs a decision or is not set up yet) or FAIL (must be fixed before real users).
Exit code 1 when anything FAILs. It changes nothing and never prints secrets.

The same checks are shown to staff in Admin → System (GET /admin/system). Names and texts are fixed English
templates with {placeholders}, so the website can translate them (components/screens/admin-system.tsx lists them,
and a test checks the lists match). Values in `params` are settings and versions, never secrets.
"""
from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings

PASS, WARN, FAIL = "PASS", "WARN", "FAIL"


@dataclass
class Check:
    level: str
    name: str
    text: str
    params: dict[str, str] = field(default_factory=dict)

    @property
    def message(self) -> str:
        out = self.text
        for k, v in self.params.items():
            out = out.replace("{" + k + "}", v)
        return out

    def out(self) -> dict:
        return {"level": self.level, "name": self.name, "text": self.text, "params": self.params}


def _c(level: str, name: str, text: str, **params: object) -> Check:
    return Check(level, name, text, {k: str(v) for k, v in params.items()})


def _config(s: Settings, stage: str) -> list[Check]:
    out: list[Check] = []
    if s.environment != "production":
        out.append(_c(FAIL, "Environment", "ENVIRONMENT is {value}; staging and production must use ENVIRONMENT=production", value=s.environment))
    else:
        try:
            s.validate_for_production()
            out.append(_c(PASS, "Environment", "Production settings are safe"))
        except RuntimeError as e:
            out.append(_c(FAIL, "Environment", "Unsafe settings: {problems}", problems=str(e).replace("Unsafe production configuration: ", "")))
    bad = [(n, u) for n, u in (("WEB_BASE_URL", s.web_base_url), ("API_BASE_URL", s.api_base_url)) if not u.startswith("https://")]
    for name, url in bad:
        out.append(_c(FAIL, "Addresses", "{setting} must be the public https address (now {url})", setting=name, url=url))
    if not bad:
        out.append(_c(PASS, "Addresses", "Website {web}, API {api}", web=s.web_base_url, api=s.api_base_url))
    if s.email_backend == "console":
        out.append(_c(WARN if stage == "staging" else FAIL, "Email", "Emails are only written to the log (EMAIL_BACKEND=console)"))
    elif "example.com" in s.email_from:
        out.append(_c(FAIL, "Email", "EMAIL_FROM is still the example address; use your verified sending address"))
    else:
        out.append(_c(PASS, "Email", "Resend, from {sender}", sender=s.email_from))
    key = s.chapa_secret_key.get_secret_value() if s.chapa_secret_key else ""
    test_key = key.startswith("CHASECK_TEST-")
    if not key:
        out.append(_c(WARN, "Payments", "No Chapa key: paid plans and paid lessons are off"))
    elif stage == "staging" and not test_key:
        out.append(_c(FAIL, "Payments", "Staging must use a Chapa TEST key (CHASECK_TEST-...), never the live key"))
    elif stage == "production" and test_key:
        out.append(_c(WARN, "Payments", "Production uses a Chapa TEST key: no real money will be taken"))
    else:
        out.append(_c(PASS, "Payments", "Chapa test key set" if test_key else "Chapa live key set"))
    from app.services import calls

    found = calls.servers(s)
    if not found:
        out.append(_c(WARN, "Video lessons", "Off: CALLS_URL, CALLS_API_KEY and CALLS_API_SECRET are not set (see docs/VIDEO_LESSONS.md)"))
    else:
        out.append(_c(PASS, "Video lessons", "Call server and backup set") if len(found) > 1
                   else _c(PASS, "Video lessons", "Call server set, no backup"))
    from app.services import push

    out.append(_c(PASS, "Phone notifications", "Firebase is set up") if push.available()
               else _c(WARN, "Phone notifications", "Off: FCM_SERVICE_ACCOUNT_JSON is not set (see docs/PUSH_NOTIFICATIONS.md)"))
    if s.rate_limit_redis_url:
        try:
            import redis

            redis.Redis.from_url(s.rate_limit_redis_url, socket_timeout=3).ping()
            out.append(_c(PASS, "Shared limits", "Redis answers"))
        except Exception as e:  # noqa: BLE001
            out.append(_c(FAIL, "Shared limits", "RATE_LIMIT_REDIS_URL is set but Redis does not answer ({error})", error=type(e).__name__))
    else:
        out.append(_c(WARN, "Shared limits", "No Redis: run only ONE backend server (limits are per server)"))
    out.append(_uploads(s))
    out.append(_c(PASS, "Recordings", "ffmpeg found") if shutil.which("ffmpeg")
               else _c(WARN, "Recordings", "ffmpeg not found: Siltigna pronunciation recordings can't be added"))
    if s.require_malware_scan and s.clamav_host:
        out.append(_c(PASS, "Malware scan", "Required, ClamAV at {host}", host=s.clamav_host))
    else:
        out.append(_c(WARN, "Malware scan", "Uploads are not scanned (set CLAMAV_HOST and REQUIRE_MALWARE_SCAN=true)"))
    if s.trusted_proxy_hops == 0:
        out.append(_c(WARN, "Visitor addresses", "TRUSTED_PROXY_HOPS is 0: after the first deploy, check sign-in IPs in Admin → Audit log"))
    else:
        out.append(_c(PASS, "Visitor addresses", "TRUSTED_PROXY_HOPS={n} (confirm IPs in Admin → Audit log)", n=s.trusted_proxy_hops))
    return out


def _uploads(s: Settings) -> Check:
    path = Path(s.upload_dir)
    if not path.is_absolute():
        return _c(WARN, "Uploads", "UPLOAD_DIR is {path}: use a mounted volume (for example /data/uploads) or files are lost on redeploy", path=s.upload_dir)
    try:
        path.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path):
            pass
    except OSError as e:
        return _c(FAIL, "Uploads", "Cannot write to {path} ({error})", path=path, error=type(e).__name__)
    return _c(PASS, "Uploads", "{path} is writable", path=path)


def code_head() -> str:
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    root = Path(__file__).resolve().parents[2]
    cfg = Config(str(root / "alembic.ini"))
    cfg.set_main_option("script_location", str(root / "alembic"))
    return ScriptDirectory.from_config(cfg).get_current_head() or ""


def database_version(db: Session) -> str | None:
    try:
        return db.execute(text("SELECT version_num FROM alembic_version")).scalar()
    except Exception:  # noqa: BLE001
        db.rollback()
        return None


def _database(db: Session) -> list[Check]:
    try:
        db.execute(text("SELECT 1"))
    except Exception as e:  # noqa: BLE001
        return [_c(FAIL, "Database", "Does not answer ({error})", error=type(e).__name__)]
    dialect = db.get_bind().dialect.name
    out = [_c(PASS, "Database", "PostgreSQL answers") if dialect == "postgresql" else _c(FAIL, "Database type", "{dialect}, not PostgreSQL", dialect=dialect)]
    head, current = code_head(), database_version(db)
    out.append(_c(PASS, "Database changes", "Up to date ({head})", head=head) if current == head
               else _c(FAIL, "Database changes", "The database is at {current}, the code needs {head}: run alembic upgrade head", current=current, head=head))
    return out


def _accounts_and_ai(db: Session) -> list[Check]:
    from app.ai.registry import DbProviderSelector
    from app.models.rbac import Role, UserRole
    from app.models.user import User

    out: list[Check] = []
    admins = db.scalars(select(User).join(UserRole, UserRole.user_id == User.id).join(Role, Role.id == UserRole.role_id)
                        .where(Role.key == "super_admin", User.is_active.is_(True))).all()
    if not admins:
        out.append(_c(FAIL, "Admin", "No super admin: python -m app.cli create-superadmin --email ... --name ..."))
    elif not any(a.mfa_enabled_at for a in admins):
        out.append(_c(FAIL, "Admin", "No super admin has 2-step verification on (admin tools stay locked)"))
    else:
        out.append(_c(PASS, "Admin", "Super admins with 2-step verification: {n}", n=sum(1 for a in admins if a.mfa_enabled_at)))
    selector = DbProviderSelector()
    adults = selector.select(db, minor=False, workload="tutor_chat")
    minors = selector.select(db, minor=True, workload="tutor_chat")
    out.append(_c(PASS, "AI tutor", "AI providers for adults: {n}", n=len(adults)) if adults
               else _c(WARN, "AI tutor", "No AI provider is on: the AI tutor shows 'unavailable' (Admin → AI providers)"))
    out.append(_c(PASS, "AI tutor (under 18)", "AI providers approved for children: {n}", n=len(minors)) if minors
               else _c(WARN, "AI tutor (under 18)", "No provider is allowed for under-18s: children see 'not available yet'"))
    return out


JOB_NAMES = {"reminders": "Study reminders job (hourly)", "weekly": "Weekly report job (Mondays)",
             "lesson_reminders": "Lesson reminders job (every 10 minutes)", "lesson_rooms": "Lesson room closing job (every 5 minutes)"}


def _jobs(db: Session) -> list[Check]:
    from app.ops.jobs import job_status

    out = []
    for j in job_status(db):
        name = JOB_NAMES.get(j["name"], j["name"])
        if j["state"] == "ok":
            out.append(_c(PASS, name, "Last success: {time}", time=j["last_success"]))
        elif j["state"] == "never ran":
            out.append(_c(WARN, name, "Never ran: check the cron service (docs/DEPLOYMENT.md)"))
        elif j["state"] == "late":
            out.append(_c(WARN, name, "Late: no success since {time}. Check the cron service.", time=j["last_success"] or "-"))
        else:
            out.append(_c(WARN, name, "The last run failed ({error}). Check the cron service logs.", error=j["error"] or "-"))
    return out


def run_checks(db: Session, settings: Settings, stage: str) -> list[Check]:
    checks = _config(settings, stage)
    db_checks = _database(db)
    checks += db_checks
    # Accounts, AI and jobs need a database that answers and is up to date (otherwise tables may be missing).
    if not any(c.level == FAIL and c.name in ("Database", "Database changes") for c in db_checks):
        checks += _accounts_and_ai(db) + _jobs(db)
    return checks


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--stage", choices=["staging", "production"], default=None)
    args = parser.parse_args(argv)
    from app.core.db import SessionLocal

    settings = get_settings()
    stage = args.stage or settings.deployment_stage
    with SessionLocal() as db:
        checks = run_checks(db, settings, stage)
    width = max(len(c.name) for c in checks)
    for c in checks:
        print(f"{c.level}  {c.name.ljust(width)}  {c.message}")
    fails, warns = sum(c.level == FAIL for c in checks), sum(c.level == WARN for c in checks)
    print(f"\n{stage}: {fails} to fix, {warns} warning(s), {sum(c.level == PASS for c in checks)} fine.")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
