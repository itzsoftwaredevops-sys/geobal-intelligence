"""Idempotent reference data seeding and strictly gated simulated demo fixtures."""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.core.schemas import UserRole
from app.db.models import (
    Crop,
    CropCalendar,
    Farm,
    Field,
    Organization,
    Permission,
    Role,
    RolePermission,
    User,
)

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

PERMISSION_CATALOG: list[tuple[str, str, str]] = [
    ("users:read_self", "users", "Read own user profile and memberships"),
    ("users:write_self", "users", "Update own profile and privacy preferences"),
    ("users:read_org", "users", "Read user profiles within own organization"),
    ("orgs:create", "organizations", "Create an organization"),
    ("orgs:read", "organizations", "Read organization metadata"),
    ("orgs:write", "organizations", "Update organization settings"),
    ("memberships:read", "organizations", "List organization memberships"),
    ("memberships:write", "organizations", "Invite or modify organization memberships"),
    ("audit_logs:read", "operations", "Read organization audit logs"),
    ("data_access_grants:read", "operations", "List cross-org data access grants"),
    ("data_access_grants:write", "operations", "Create or revoke cross-org data access grants"),
    ("farms:read", "agriculture", "Read farms and fields"),
    ("farms:write", "agriculture", "Create or update farms and fields"),
    ("observations:write", "observations", "Submit field observations and photos"),
    ("expert_reviews:write", "observations", "Submit expert diagnosis verification"),
    ("ml:read", "ml", "Read ML registry and evaluation runs"),
    ("ml:promote", "ml", "Promote validated ML models (MFA required)"),
]

ROLE_PERMISSION_MAP: dict[UserRole, list[str]] = {
    UserRole.FARMER: [
        "users:read_self",
        "users:write_self",
        "orgs:read",
        "farms:read",
        "farms:write",
        "observations:write",
    ],
    UserRole.FARM_MANAGER: [
        "users:read_self",
        "users:write_self",
        "orgs:read",
        "farms:read",
        "farms:write",
        "observations:write",
    ],
    UserRole.EXTENSION_OFFICER: [
        "users:read_self",
        "users:write_self",
        "users:read_org",
        "orgs:read",
        "memberships:read",
        "farms:read",
        "observations:write",
    ],
    UserRole.AGRONOMIST: [
        "users:read_self",
        "users:write_self",
        "users:read_org",
        "orgs:read",
        "memberships:read",
        "farms:read",
        "expert_reviews:write",
    ],
    UserRole.RESEARCHER: [
        "users:read_self",
        "users:write_self",
        "orgs:read",
        "ml:read",
    ],
    UserRole.ORGANIZATION_ADMIN: [
        "users:read_self",
        "users:write_self",
        "users:read_org",
        "orgs:create",
        "orgs:read",
        "orgs:write",
        "memberships:read",
        "memberships:write",
        "audit_logs:read",
        "data_access_grants:read",
        "data_access_grants:write",
        "farms:read",
        "farms:write",
        "observations:write",
    ],
    UserRole.COUNTRY_ADMIN: [
        "users:read_self",
        "users:write_self",
        "orgs:read",
        "audit_logs:read",
        "data_access_grants:read",
    ],
    UserRole.GLOBAL_ADMIN: [code for code, _, _ in PERMISSION_CATALOG],
}

INITIAL_CALENDARS: list[tuple[str, str, str, str, str, int, int]] = [
    # (country_code, region, crop_code, stage_code, stage_name, start_day, end_day)
    ("NG", "Northern Savannah (Draft)", "maize", "EMERGENCE", "Emergence", 0, 10),
    ("NG", "Northern Savannah (Draft)", "maize", "VEGETATIVE", "Vegetative (V1-VT)", 11, 55),
    ("NG", "Northern Savannah (Draft)", "maize", "FLOWERING", "Tasseling & Silking", 56, 75),
    ("NG", "Northern Savannah (Draft)", "maize", "GRAIN_FILL", "Grain Fill & Harvest", 76, 115),
    ("NG", "Fadama Lowland (Draft)", "rice", "ESTABLISHMENT", "Transplanting / Emergence", 0, 20),
    ("NG", "Fadama Lowland (Draft)", "rice", "TILLERING", "Tillering & Vegetative", 21, 60),
    ("NG", "Fadama Lowland (Draft)", "rice", "FLOWERING", "Panicle & Flowering", 61, 90),
    ("NG", "Fadama Lowland (Draft)", "rice", "MATURITY", "Grain Fill & Harvest", 91, 125),
    ("NG", "Dryland Savannah (Draft)", "sorghum", "EMERGENCE", "Emergence", 0, 12),
    ("NG", "Dryland Savannah (Draft)", "sorghum", "VEGETATIVE", "Vegetative Growth", 13, 55),
    ("NG", "Dryland Savannah (Draft)", "sorghum", "BOOTING", "Booting & Flowering", 56, 85),
    ("NG", "Dryland Savannah (Draft)", "sorghum", "MATURITY", "Grain Fill & Harvest", 86, 125),
]

DRAFT_CALENDAR_ATTRIBUTION = (
    "GEOBAL Baseline Agronomic Calendar Draft — Pending NARS/FAO Country Validation"
)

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
    """Idempotently seed canonical RBAC roles (8), permissions, mappings, and crops (3)."""
    roles_added = 0
    role_by_enum: dict[UserRole, Role] = {}
    for role_enum, description in ROLE_DESCRIPTIONS.items():
        role_row = session.scalar(sa.select(Role).where(Role.name == role_enum.value))
        if role_row is None:
            role_row = Role(name=role_enum.value, description=description)
            session.add(role_row)
            session.flush()
            roles_added += 1
        role_by_enum[role_enum] = role_row

    permissions_added = 0
    perm_by_code: dict[str, Permission] = {}
    for code, domain, desc in PERMISSION_CATALOG:
        perm_row = session.scalar(sa.select(Permission).where(Permission.code == code))
        if perm_row is None:
            perm_row = Permission(code=code, domain=domain, description=desc)
            session.add(perm_row)
            session.flush()
            permissions_added += 1
        perm_by_code[code] = perm_row

    mappings_added = 0
    for role_enum, codes in ROLE_PERMISSION_MAP.items():
        role_row = role_by_enum[role_enum]
        for code in codes:
            perm_row = perm_by_code[code]
            existing_map = session.scalar(
                sa.select(RolePermission).where(
                    RolePermission.role_id == role_row.id,
                    RolePermission.permission_id == perm_row.id,
                )
            )
            if existing_map is None:
                session.add(RolePermission(role_id=role_row.id, permission_id=perm_row.id))
                mappings_added += 1

    crop_by_code: dict[str, Crop] = {}
    crops_added = 0
    for crop_data in INITIAL_CROPS:
        code = str(crop_data["code"])
        crop_row = session.scalar(sa.select(Crop).where(Crop.code == code))
        if crop_row is None:
            crop_row = Crop(
                code=code,
                common_name=str(crop_data["common_name"]),
                scientific_name=str(crop_data["scientific_name"]),
                localized_names=crop_data["localized_names"],  # type: ignore[arg-type]
                active=True,
            )
            session.add(crop_row)
            session.flush()
            crops_added += 1
        crop_by_code[code] = crop_row

    calendars_added = 0
    for country, region, crop_code, stage_code, stage_name, start_day, end_day in INITIAL_CALENDARS:
        crop_row = crop_by_code[crop_code]
        cal_exists = session.scalar(
            sa.select(CropCalendar).where(
                CropCalendar.country_code == country,
                CropCalendar.region == region,
                CropCalendar.crop_id == crop_row.id,
                CropCalendar.stage_code == stage_code,
            )
        )
        if cal_exists is None:
            session.add(
                CropCalendar(
                    country_code=country,
                    region=region,
                    crop_id=crop_row.id,
                    stage_code=stage_code,
                    stage_name=stage_name,
                    start_day_offset=start_day,
                    end_day_offset=end_day,
                    source_attribution=DRAFT_CALENDAR_ATTRIBUTION,
                )
            )
            calendars_added += 1

    session.commit()
    return {
        "roles_added": roles_added,
        "crops_added": crops_added,
        "permissions_added": permissions_added,
        "role_permissions_added": mappings_added,
        "calendars_added": calendars_added,
    }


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
