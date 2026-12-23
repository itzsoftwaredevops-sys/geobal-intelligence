"""Verify demo seed isolation: every synthetic record carries is_simulated=True."""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import sqlalchemy as sa
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[1]
API_ROOT = REPO_ROOT / "services" / "api"


def verify_demo_seed() -> dict[str, int | bool]:
    """Run Alembic upgrade + reference/demo seeds on a temp SQLite DB and verify isolation."""
    sys.path.insert(0, str(API_ROOT))
    sys.path.insert(0, str(REPO_ROOT))
    from alembic import command
    from alembic.config import Config
    from app.db.models import Farm, Field, Organization, User
    from app.db.seed import seed_demo_data, seed_reference_data
    from app.db.session import create_db_engine

    with tempfile.TemporaryDirectory() as tmp:
        db_file = Path(tmp) / "demo_verify.db"
        db_url = f"sqlite:///{db_file.as_posix()}"

        cfg = Config(str(API_ROOT / "alembic.ini"))
        cfg.set_main_option("script_location", str(API_ROOT / "alembic"))
        cfg.set_main_option("sqlalchemy.url", db_url)
        command.upgrade(cfg, "head")

        engine = create_db_engine(db_url)
        try:
            with Session(engine) as db:
                ref_counts = seed_reference_data(db)

                # Production demo seed MUST raise RuntimeError.
                blocked_in_prod = False
                try:
                    seed_demo_data(db, env="production")
                except RuntimeError:
                    blocked_in_prod = True
                if not blocked_in_prod:
                    raise AssertionError("seed_demo_data MUST fail in production environment!")

                seed_demo_data(db, env="demo")

                orgs = db.scalars(sa.select(Organization)).all()
                users = db.scalars(sa.select(User)).all()
                farms = db.scalars(sa.select(Farm)).all()
                fields = db.scalars(sa.select(Field)).all()

                if not (orgs and users and farms and fields):
                    raise AssertionError("Expected non-empty demo fixtures after seed_demo_data.")

                for label, rows in (
                    ("Organization", orgs),
                    ("User", users),
                    ("Farm", farms),
                    ("Field", fields),
                ):
                    if any(not row.is_simulated for row in rows):
                        raise AssertionError(f"Non-simulated {label} found in demo seed!")

                return {
                    "roles_added": ref_counts["roles_added"],
                    "crops_added": ref_counts["crops_added"],
                    "calendars_added": ref_counts["calendars_added"],
                    "demo_orgs": len(orgs),
                    "demo_users": len(users),
                    "demo_farms": len(farms),
                    "demo_fields": len(fields),
                    "production_seed_blocked": blocked_in_prod,
                    "all_demo_records_simulated": True,
                }
        finally:
            engine.dispose()


def main() -> int:
    report = verify_demo_seed()
    print("DEMO_SEED_VERIFICATION=PASSED")
    for k, v in report.items():
        print(f"  {k}: {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
