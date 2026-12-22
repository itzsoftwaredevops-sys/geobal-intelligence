"""Database engine, session factory, and health check helpers."""

from __future__ import annotations

from collections.abc import Generator

import sqlalchemy as sa
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.core.schemas import ComponentHealth, ComponentStatus


def create_db_engine(database_url: str, echo: bool = False) -> Engine:
    """Create SQLAlchemy 2.0 engine configured safely for PostgreSQL or SQLite."""
    kwargs: dict[str, object] = {"echo": echo, "pool_pre_ping": True}
    if database_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    return sa.create_engine(database_url, **kwargs)


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def check_database_health(engine: Engine) -> ComponentHealth:
    try:
        with engine.connect() as conn:
            conn.execute(sa.text("SELECT 1"))
        return ComponentHealth(status=ComponentStatus.HEALTHY, detail="database SELECT 1 ok")
    except SQLAlchemyError as exc:
        return ComponentHealth(status=ComponentStatus.UNAVAILABLE, detail=str(exc))


_default_engine: Engine | None = None
_default_session_factory: sessionmaker[Session] | None = None


def get_default_engine(settings: Settings | None = None) -> Engine:
    global _default_engine
    if _default_engine is None:
        cfg = settings or get_settings()
        _default_engine = create_db_engine(cfg.database_url, echo=cfg.db_echo)
    return _default_engine


def get_db() -> Generator[Session, None, None]:
    global _default_session_factory
    if _default_session_factory is None:
        _default_session_factory = make_session_factory(get_default_engine())
    db = _default_session_factory()
    try:
        yield db
    finally:
        db.close()
