"""Verify Alembic migrations apply and downgrade cleanly."""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from asd_api.db.base import create_db_engine

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_alembic_upgrade_and_downgrade(tmp_path: Path) -> None:
    db_path = tmp_path / "alembic_test.db"
    db_url = f"sqlite:///{db_path}"

    cfg = Config(str(REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(REPO_ROOT / "migrations"))
    cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(cfg, "head")
    engine = create_db_engine(db_url)
    tables = set(inspect(engine).get_table_names())
    expected_tables = {
        "users",
        "organizations",
        "organization_members",
        "assessments",
        "specifications",
        "endpoints",
        "findings",
        "evidence",
        "jobs",
        "test_identities",
        "authorization_policies",
        "test_runs",
        "test_results",
        "reports",
        "audit_logs",
    }
    assert expected_tables.issubset(tables)

    command.downgrade(cfg, "base")
    tables_after = set(inspect(engine).get_table_names())
    assert "assessments" not in tables_after
