"""Fail-closed scientific model promotion gates & governance schemas (Phase 26I, OD-ML-09/12)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

CROPVISION_PRODUCTION_MODEL_STATUS = "NOT_TRAINED"
OPERATIONAL_BLOCKERS_TOTAL = 16
OPERATIONAL_BLOCKERS_OPEN = 16
SEC_001_HOLD_ACTIVE = True

REQUIRED_PROMOTION_CRITERIA = (
    "dataset_authorization_and_licensing",
    "consent_and_privacy_approval",
    "agronomic_taxonomy_validation",
    "annotation_quality_verified",
    "dataset_provenance_verified",
    "leakage_prevention_verified",
    "training_reproducibility_verified",
    "held_out_evaluation_verified",
    "scientific_performance_thresholds_passed",
    "calibration_verified",
    "unknown_and_uncertainty_verified",
    "robustness_evaluation_verified",
    "subgroup_evaluation_verified",
    "artifact_integrity_and_authenticity_verified",
    "runtime_compatibility_verified",
    "resource_constraints_verified",
    "security_approval",
    "scientific_expert_approval",
    "governance_approval",
    "project_owner_authorization",
)


@dataclass(frozen=True)
class PromotionEvidenceBundle:
    criteria_status: dict[str, bool]
    is_synthetic_only: bool = True
    evaluation_evidence_class: str = "SYNTHETIC_METRIC_ONLY"
    artifact_integrity_valid: bool = False
    artifact_authenticity_verified: bool = False
    evaluation_valid: bool = False
    sec_001_hold_active: bool = SEC_001_HOLD_ACTIVE
    operational_blockers_open: int = OPERATIONAL_BLOCKERS_OPEN
    expert_approval_present: bool = False
    owner_authorization_present: bool = False


@dataclass(frozen=True)
class PromotionDecision:
    approved: bool
    status: str  # "BLOCKED" | "APPROVED_PENDING_ACTIVATION"
    blocking_reasons: tuple[str, ...]
    production_model_status: str = CROPVISION_PRODUCTION_MODEL_STATUS
    deployment_authorized: bool = False
    operational_authorization_produced: bool = False


def evaluate_scientific_promotion(bundle: PromotionEvidenceBundle) -> PromotionDecision:
    """Strictly evaluate all 20 scientific & governance criteria (fail-closed)."""
    reasons: list[str] = []

    if bundle.is_synthetic_only or bundle.evaluation_evidence_class == "SYNTHETIC_METRIC_ONLY":
        reasons.append(
            "Synthetic-only data/metrics cannot satisfy real-world scientific promotion (GOV-04)."
        )
    if not bundle.artifact_integrity_valid or not bundle.artifact_authenticity_verified:
        reasons.append("Artifact integrity or publisher authenticity is not verified (GOV-05).")
    if not bundle.evaluation_valid:
        reasons.append("Held-out scientific evaluation evidence is missing or invalid (GOV-06).")
    if not bundle.expert_approval_present:
        reasons.append("Qualified scientific/agronomic expert approval is missing (GOV-02).")
    if not bundle.owner_authorization_present:
        reasons.append("Explicit Project Owner promotion authorization is missing (GOV-03).")
    if bundle.sec_001_hold_active:
        reasons.append("SEC-001 operational security hold remains ACTIVE (GOV-07).")
    if bundle.operational_blockers_open > 0:
        reasons.append(
            f"{bundle.operational_blockers_open}/{OPERATIONAL_BLOCKERS_TOTAL} operational "
            "blockers remain OPEN (GOV-09)."
        )

    for key in REQUIRED_PROMOTION_CRITERIA:
        if not bundle.criteria_status.get(key, False):
            reasons.append(f"Required criterion not satisfied: {key}")

    return PromotionDecision(
        approved=(len(reasons) == 0),
        status="BLOCKED" if reasons else "APPROVED_PENDING_ACTIVATION",
        blocking_reasons=tuple(reasons),
        production_model_status=CROPVISION_PRODUCTION_MODEL_STATUS,
        deployment_authorized=False,
        operational_authorization_produced=False,
    )


def build_drift_monitoring_contract() -> dict[str, Any]:
    return {
        "schema_version": "1.0.0",
        "auto_retrain_enabled": False,
        "feedback_collection_active": False,
        "tracked_signals": [
            "prediction_confidence_distribution",
            "abstention_rate",
            "image_quality_rejection_rate",
            "unsupported_crop_request_rate",
        ],
        "escalation_policy": "Notify ML maintainer & hold automatic promotion on sustained drift.",
    }


def build_rollback_policy() -> dict[str, Any]:
    return {
        "schema_version": "1.0.0",
        "default_fallback_backend": "NotTrainedInferenceBackend",
        "unknown_model_version_behavior": "FAIL_CLOSED_MODEL_UNAVAILABLE",
        "rollback_triggers": [
            "artifact_integrity_failure",
            "taxonomy_version_mismatch",
            "sustained_abstention_or_error_spike",
            "security_hold_reactivation",
        ],
    }
