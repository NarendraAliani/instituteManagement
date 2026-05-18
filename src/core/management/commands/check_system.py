from __future__ import annotations

import os
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from core.env_validation import validate_environment


class Command(BaseCommand):
    help = "Pre-flight diagnostics: env validation, DB/Redis connectivity, migrations, static/media sanity, Celery broker/worker hints."

    def add_arguments(self, parser):
        parser.add_argument(
            "--strict",
            action="store_true",
            help="Treat warnings as errors (recommended for CI/Docker).",
        )
        parser.add_argument(
            "--no-celery",
            action="store_true",
            help="Skip Celery broker/worker checks.",
        )
        parser.add_argument(
            "--json",
            action="store_true",
            help="Machine-readable output (minimal JSON).",
        )

    def handle(self, *args, **options):
        strict = bool(options["strict"])
        skip_celery = bool(options["no_celery"])

        results: dict[str, object] = {"ok": True, "checks": []}

        def add_check(name: str, ok: bool, message: str, hint: str = "", *, level: str | None = None):
            lvl = level or ("OK" if ok else "FAIL")
            results["checks"].append({"name": name, "ok": ok, "level": lvl, "message": message, "hint": hint})
            if not ok and lvl == "FAIL":
                results["ok"] = False

        # ---- ENV validation ----
        issues = validate_environment(strict=strict)
        env_errors = [i for i in issues if i.level == "ERROR" or (strict and i.level == "WARN")]
        if env_errors:
            msg = "; ".join([f"{i.key}: {i.message}" for i in env_errors[:4]])
            hint = env_errors[0].hint if env_errors else ""
            add_check("env", False, msg, hint)
        else:
            add_check("env", True, "Environment looks sane.")

        # ---- DB connectivity ----
        try:
            connection.ensure_connection()
            add_check("db", True, f"Database OK ({connection.vendor}).")
        except Exception as exc:
            add_check("db", False, f"Database connection failed: {exc}", "Verify DATABASE_URL / DB_* vars and that Postgres is running (Docker: `docker compose up db`).")

        # ---- Redis connectivity (optional in dev; required for Celery) ----
        redis_location = ""
        try:
            cache_conf = getattr(settings, "CACHES", {}).get("default", {})
            redis_location = cache_conf.get("LOCATION", "")
        except Exception:
            redis_location = ""

        redis_url = os.getenv("REDIS_URL", redis_location) or ""
        if redis_url.startswith("redis://") or redis_url.startswith("rediss://"):
            try:
                import redis  # type: ignore

                client = redis.from_url(redis_url, socket_connect_timeout=1, socket_timeout=1)
                client.ping()
                add_check("redis", True, "Redis OK.")
            except Exception as exc:
                add_check("redis", False, f"Redis unreachable: {exc}", "Start Redis (Docker: `docker compose up redis`) or fix REDIS_URL.")
        else:
            add_check("redis", True, "Redis not configured (OK for SQLite-only local dev).")

        # ---- Migration consistency ----
        try:
            executor = MigrationExecutor(connection)
            targets = executor.loader.graph.leaf_nodes()
            plan = executor.migration_plan(targets)
            if plan:
                add_check(
                    "migrations",
                    False if strict else True,
                    f"Pending migrations: {len(plan)}" + ("" if strict else " (non-fatal)"),
                    "Run `python manage.py migrate`.",
                    level="FAIL" if strict else "WARN",
                )
            else:
                add_check("migrations", True, "No pending migrations.")
        except Exception as exc:
            add_check("migrations", False, f"Migration check failed: {exc}", "If DB is down, fix DB first. Otherwise check migration files.")

        # ---- Static/media directories ----
        try:
            base_dir = Path(getattr(settings, "BASE_DIR", Path(__file__).resolve()))
            static_dir = Path(getattr(settings, "STATIC_ROOT", base_dir / "staticfiles"))
            media_dir = Path(getattr(settings, "MEDIA_ROOT", base_dir / "media"))
            if not static_dir.exists():
                add_check(
                    "static",
                    False if strict else True,
                    f"STATIC_ROOT missing: {static_dir}" + ("" if strict else " (non-fatal)"),
                    "Create it or run `python manage.py collectstatic` (prod).",
                    level="FAIL" if strict else "WARN",
                )
            else:
                add_check("static", True, "Static directory OK.")
            if not media_dir.exists():
                add_check(
                    "media",
                    False if strict else True,
                    f"MEDIA_ROOT missing: {media_dir}" + ("" if strict else " (non-fatal)"),
                    "Create it (local dev can be empty).",
                    level="FAIL" if strict else "WARN",
                )
            else:
                add_check("media", True, "Media directory OK.")
        except Exception as exc:
            add_check("static/media", False, f"Static/media check failed: {exc}")

        # ---- Celery broker + worker availability (best-effort) ----
        if not skip_celery:
            try:
                from celery import current_app  # type: ignore

                # Broker connectivity is implied if ping returns any worker responses.
                replies = current_app.control.ping(timeout=1.5)
                if replies:
                    add_check("celery", True, f"Celery worker online ({len(replies)} responding).")
                else:
                    # Not strictly fatal in local dev; fatal in strict.
                    add_check(
                        "celery",
                        False if strict else True,
                        "No Celery workers responded to ping." + ("" if strict else " (non-fatal)"),
                        "Start a worker (Docker: `docker compose up celery`; local: `celery -A config worker -l info`).",
                        level="FAIL" if strict else "WARN",
                    )
            except Exception as exc:
                add_check(
                    "celery",
                    False if strict else True,
                    f"Celery check failed: {exc}" + ("" if strict else " (non-fatal)"),
                    "Ensure broker is configured and reachable (Redis) and Celery is installed.",
                    level="FAIL" if strict else "WARN",
                )

        if options["json"]:
            import json

            self.stdout.write(json.dumps(results, indent=2, default=str))
        else:
            ok = bool(results["ok"])
            style = self.style.SUCCESS if ok else self.style.ERROR
            self.stdout.write(style("System check: OK" if ok else "System check: ISSUES FOUND"))
            for chk in results["checks"]:
                lvl = chk.get("level") or ("OK" if chk["ok"] else "FAIL")
                prefix = f"[{lvl}]"
                self.stdout.write(f"{prefix} {chk['name']}: {chk['message']}")
                if chk.get("hint") and not chk["ok"]:
                    self.stdout.write(f"    hint: {chk['hint']}")

        if not results["ok"]:
            raise SystemExit(1)
