"""SQLAlchemy 2.0 declarative base, dialect-safe types, and shared mixins."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

import sqlalchemy as sa
from geoalchemy2 import Geometry
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.engine import Dialect
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import CHAR, TypeDecorator

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = sa.MetaData(naming_convention=NAMING_CONVENTION)


class GUID(TypeDecorator[uuid.UUID]):
    """Platform-independent UUID type (PostgreSQL UUID or SQLite CHAR(36))."""

    impl = CHAR
    cache_ok = True

    def load_dialect_impl(self, dialect: Dialect | None) -> sa.types.TypeEngine[Any]:
        if dialect is None:
            return CHAR(36)
        if dialect.name == "postgresql":
            return dialect.type_descriptor(PG_UUID(as_uuid=True))
        return dialect.type_descriptor(CHAR(36))

    def process_bind_param(self, value: Any, dialect: Dialect) -> str | None:
        if value is None:
            return None
        parsed = value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))
        return str(parsed)

    def process_result_value(self, value: Any, dialect: Dialect) -> uuid.UUID | None:
        if value is None:
            return None
        return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))


class JSONType(TypeDecorator[Any]):
    """Uses PostgreSQL JSONB and generic JSON on other dialects."""

    impl = sa.JSON
    cache_ok = True

    def load_dialect_impl(self, dialect: Dialect | None) -> sa.types.TypeEngine[Any]:
        if dialect is None:
            return sa.JSON()
        if dialect.name == "postgresql":
            return dialect.type_descriptor(JSONB())
        return dialect.type_descriptor(sa.JSON())


class GeoGeometry(TypeDecorator[Any]):
    """Uses PostGIS GEOMETRY(..., 4326) on PostgreSQL and TEXT (WKT/GeoJSON) on SQLite.

    Named GiST spatial indexes are explicitly created in the PostgreSQL migration path.
    """

    impl = sa.Text
    cache_ok = True
    spatial_index: bool = False
    use_typmod: bool = True
    use_N_D_index: bool = False
    dimension: int = 2

    def __init__(self, geometry_type: str = "POINT", srid: int = 4326) -> None:
        super().__init__()
        self.geometry_type = geometry_type
        self.srid = srid

    def load_dialect_impl(self, dialect: Dialect | None) -> sa.types.TypeEngine[Any]:
        if dialect is None:
            return sa.Text()
        if dialect.name == "postgresql":
            return dialect.type_descriptor(
                Geometry(
                    geometry_type=self.geometry_type,
                    srid=self.srid,
                    spatial_index=False,
                )
            )
        return dialect.type_descriptor(sa.Text())


def utc_now() -> datetime:
    return datetime.now(UTC)


class UUIDPrimaryKeyMixin:
    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )


class SimulatedMixin:
    is_simulated: Mapped[bool] = mapped_column(
        sa.Boolean(), nullable=False, default=False, server_default=sa.false()
    )
