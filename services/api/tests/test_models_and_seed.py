"""Tests for reference seeding, demo isolation, production guards, and schema constraints."""

from __future__ import annotations

import pytest
import sqlalchemy as sa
from app.db.models import Crop, Farm, Field, Observation, Organization, Role, User
from app.db.seed import seed_demo_data, seed_reference_data
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session


def test_seed_reference_data_is_idempotent(db_session: Session) -> None:
    first = seed_reference_data(db_session)
    assert first["roles_added"] == 8
    assert first["crops_added"] == 3
    assert first["permissions_added"] > 10
    assert first["role_permissions_added"] > 20
    assert first["calendars_added"] == 12

    second = seed_reference_data(db_session)
    assert second == {
        "roles_added": 0,
        "crops_added": 0,
        "permissions_added": 0,
        "role_permissions_added": 0,
        "calendars_added": 0,
    }

    role_count = db_session.scalar(sa.select(sa.func.count()).select_from(Role))
    crop_count = db_session.scalar(sa.select(sa.func.count()).select_from(Crop))
    assert role_count == 8
    assert crop_count == 3


def test_demo_seed_blocked_in_production(db_session: Session) -> None:
    with pytest.raises(RuntimeError, match="forbidden in production"):
        seed_demo_data(db_session, env="production")


def test_demo_seed_tags_all_records_simulated(db_session: Session) -> None:
    result = seed_demo_data(db_session, env="demo")
    assert result["organizations_added"] == 1
    assert result["farms_added"] == 1
    assert result["fields_added"] == 1

    # Re-running is idempotent
    second = seed_demo_data(db_session, env="demo")
    assert second["organizations_added"] == 0

    org = db_session.scalar(sa.select(Organization))
    farm = db_session.scalar(sa.select(Farm))
    field = db_session.scalar(sa.select(Field))
    assert org is not None and org.is_simulated is True
    assert farm is not None and farm.is_simulated is True
    assert field is not None and field.is_simulated is True


def test_observation_idempotency_key_unique_per_org(db_session: Session) -> None:
    org = Organization(name="Org", slug="org-idem", country_code="NG")
    user = User(email="idem@example.invalid", password_hash="hashed")  # noqa: S106
    db_session.add_all([org, user])
    db_session.flush()

    farm = Farm(
        organization_id=org.id,
        owner_user_id=user.id,
        name="F",
        country_code="NG",
        admin_region="K",
    )
    db_session.add(farm)
    db_session.flush()

    field = Field(organization_id=org.id, farm_id=farm.id, name="P")
    db_session.add(field)
    db_session.flush()

    db_session.add(
        Observation(
            organization_id=org.id,
            farm_id=farm.id,
            field_id=field.id,
            submitted_by=user.id,
            client_idempotency_key="offline-uuid-001",
        )
    )
    db_session.commit()

    db_session.add(
        Observation(
            organization_id=org.id,
            farm_id=farm.id,
            field_id=field.id,
            submitted_by=user.id,
            client_idempotency_key="offline-uuid-001",
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
