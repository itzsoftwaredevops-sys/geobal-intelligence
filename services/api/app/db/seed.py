"""Idempotent reference data seeding and strictly gated simulated demo fixtures."""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.core.schemas import UserRole
from app.db.models import Crop, Farm, Field, Organization, Role, User

ROLE_DESCRIPTIONS: dict[UserRole, str] = {
    UserRole.FARMER: "Smallholder or commercial grower managing own farms and observations.",
    UserRole.FARM_MANAGER: "Manages explicitly assigned farms via farm_memberships.",
    UserRole.EXTENSION_OFFICER: "Supports farmer clusters and submits scouting reports.",
    UserRole.AGRONOMIST: "Verifies diagnoses, records expert reviews, and validates guidance.",
    UserRole.RESEARCHER: "Manages datasets, experiments, and ML evaluations.",
    UserRole.ORGANIZATION_ADMIN: "Administers a single organization tenant.",
    UserRole.COUNTRY_ADMIN: "Monitors anonymized country-level food-security indicators.",
    UserRole.GLOBAL_ADMIN: "Global platform administrator with mandatory MFA.",
}

INITIAL_CROPS: list[dict[str, object]] = [
    {
        "code": "maize",
        "common_name": "Maize",
        "scientific_name": "Zea mays",
        "localized_names": {
            "en": "Maize",
            "ha": "Masara",
            "yo": "Àgbàdo",
            "ig": "Ọka",
            "fr": "Maïs",
        },
    },
    {
        "code": "rice",
        "common_name": "Rice",
        "scientific_name": "Oryza sativa / Oryza glaberrima",
        "localized_names": {
            "en": "Rice",
            "ha": "Shinkafa",
            "yo": "Ìrẹsì",
            "ig": "Osikapa",
            "fr": "Riz",
        },
    },
    {
        "code": "sorghum",
        "common_name": "Sorghum",
        "scientific_name": "Sorghum bicolor",
        "localized_names": {
            "en": "Sorghum",
            "ha": "Dawa",
            "yo": "Ọkà bàbà",
            "ig": "Ọka sọrgọm",
            "fr": "Sorgho",
        },
    },
]


def seed_reference_data(session: Session) -> dict[str, int]:
    """Idempotently seed canonical RBAC roles (8) and initial crops (3)."""
    roles_added = 0
    for role_enum, description in ROLE_DESCRIPTIONS.items():
        exists = session.scalar(sa.select(Role).where(Role.name == role_enum.value))
        if exists is None:
            session.add(Role(name=role_enum.value, description=description))
            roles_added += 1

    crops_added = 0
    for crop_data in INITIAL_CROPS:
        code = str(crop_data["code"])
        crop_exists = session.scalar(sa.select(Crop).where(Crop.code == code))
        if crop_exists is None:
            session.add(
                Crop(
                    code=code,
                    common_name=str(crop_data["common_name"]),
                    scientific_name=str(crop_data["scientific_name"]),
                    localized_names=crop_data["localized_names"],  # type: ignore[arg-type]
                    active=True,
                )
            )
            crops_added += 1

    session.commit()
    return {"roles_added": roles_added, "crops_added": crops_added}


def seed_demo_data(session: Session, env: str) -> dict[str, int]:
    """Seed clearly labeled synthetic fixtures (is_simulated=True). Blocked in production."""
    if env.lower() in {"production", "prod"}:
        raise RuntimeError("Demo seeding is strictly forbidden in production environments")

    org = session.scalar(sa.select(Organization).where(Organization.slug == "geobal-demo-coop"))
    if org is not None:
        return {"organizations_added": 0, "farms_added": 0, "fields_added": 0}

    demo_org = Organization(
        name="GEOBAL Demo Cooperative (SIMULATED)",
        slug="geobal-demo-coop",
        org_type="COOPERATIVE",
        country_code="NG",
        timezone="Africa/Lagos",
        is_simulated=True,
    )
    demo_user = User(
        email="demo-farmer@example.invalid",
        full_name="Demo Farmer (SIMULATED)",
        password_hash="LOCKED_DEMO_ACCOUNT_DO_NOT_LOGIN",  # noqa: S106
        preferred_language="en",
        is_simulated=True,
    )
    session.add_all([demo_org, demo_user])
    session.flush()

    demo_farm = Farm(
        organization_id=demo_org.id,
        owner_user_id=demo_user.id,
        name="Kano North Cooperative Plot (SIMULATED)",
        country_code="NG",
        admin_region="Kano (Demo)",
        total_area_ha=3.4,
        is_simulated=True,
    )
    session.add(demo_farm)
    session.flush()

    demo_field = Field(
        organization_id=demo_org.id,
        farm_id=demo_farm.id,
        name="East Ridge Maize Block (SIMULATED)",
        computed_area_ha=2.0,
        soil_type="sandy_loam",
        irrigation_type="rainfed",
        is_simulated=True,
    )
    session.add(demo_field)
    session.commit()
    return {"organizations_added": 1, "farms_added": 1, "fields_added": 1}
