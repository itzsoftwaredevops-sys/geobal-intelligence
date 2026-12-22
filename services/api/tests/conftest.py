"""Shared pytest fixtures for GEOBAL API tests."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from app.adapters.cache import InMemoryCacheAdapter
from app.adapters.queue import InMemoryTaskQueue
from app.adapters.storage import LocalFilesystemStorageAdapter
from app.core.config import Settings
from app.db.session import create_db_engine, make_session_factory
from app.main import create_app
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

API_ROOT = Path(__file__).resolve().parents[1]


def make_alembic_config(database_url: str) -> Config:
    cfg = Config(str(API_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(API_ROOT / "alembic"))
    cfg.set_main_option("sqlalchemy.url", database_url)
    return cfg


@pytest.fixture()
def temp_db_url(tmp_path: Path) -> str:
    db_file = tmp_path / "test_geobal.db"
    return f"sqlite:///{db_file.as_posix()}"


@pytest.fixture()
def migrated_engine(temp_db_url: str) -> Iterator[Engine]:
    alembic_cfg = make_alembic_config(temp_db_url)
    command.upgrade(alembic_cfg, "head")
    engine = create_db_engine(temp_db_url)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture()
def db_session(migrated_engine: Engine) -> Iterator[Session]:
    factory = make_session_factory(migrated_engine)
    with factory() as session:
        yield session


@pytest.fixture()
def test_client(tmp_path: Path, migrated_engine: Engine, temp_db_url: str) -> Iterator[TestClient]:
    settings = Settings(
        geobal_env="development",
        database_url=temp_db_url,
        storage_backend="local",
        local_storage_dir=str(tmp_path / "storage"),
        redis_url="memory://test",
    )
    app = create_app(
        settings=settings,
        db_engine=migrated_engine,
        cache=InMemoryCacheAdapter(healthy=True),
        storage=LocalFilesystemStorageAdapter(tmp_path / "storage", healthy=True),
        queue=InMemoryTaskQueue(),
    )
    with TestClient(app) as client:
        yield client
