"""Versioned scientific crop taxonomy contract (Phase 26A, OD-ML-01).

Establishes explicit proposed research taxonomy without claiming validated agronomic disease
recognition or authorizing production model classes. Qualified plant pathologist review and
separate governance approval are required before any proposed class can become validated.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum

DEFAULT_TAXONOMY_VERSION = "0.1.0-proposed"
UNKNOWN_LABEL = "UNKNOWN"
UNSUPPORTED_LABEL = "UNSUPPORTED"
_ID_RE = re.compile(r"^[a-z][a-z0-9_]{1,63}$")
_SEMVER_RE = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+(?:-[a-z0-9.]+)?$")


class TaxonStatus(StrEnum):
    PROPOSED_RESEARCH = "PROPOSED_RESEARCH"
    SCIENTIFICALLY_VALIDATED = "SCIENTIFICALLY_VALIDATED"


@dataclass(frozen=True)
class ExpertValidationEvidence:
    """Attestation required before any taxon can transition away from PROPOSED_RESEARCH."""

    reviewer_id: str
    qualification_reference: str
    evidence_uri_or_ref: str
    taxonomy_version: str
    is_synthetic: bool = False
    approved: bool = False


@dataclass(frozen=True)
class CropTaxon:
    crop_id: str
    display_name: str
    status: TaxonStatus = TaxonStatus.PROPOSED_RESEARCH
    pathologist_review_required: bool = True
    production_supported: bool = False


@dataclass(frozen=True)
class DiseaseProposal:
    disease_id: str
    crop_id: str
    display_name: str
    status: TaxonStatus = TaxonStatus.PROPOSED_RESEARCH
    pathologist_review_required: bool = True
    evidence_reference: str | None = None
    production_supported: bool = False


@dataclass(frozen=True)
class LabelClassification:
    status: str  # "KNOWN_PROPOSED" | "KNOWN_VALIDATED" | "UNKNOWN" | "UNSUPPORTED"
    crop_id: str | None
    label_id: str
    production_eligible: bool
    reason: str


class TaxonomyRegistry:
    """Immutable, strictly validated taxonomy registry with fail-closed production gates."""

    def __init__(
        self,
        *,
        version: str,
        crops: tuple[CropTaxon, ...],
        proposals: tuple[DiseaseProposal, ...],
        unknown_label: str = UNKNOWN_LABEL,
        unsupported_label: str = UNSUPPORTED_LABEL,
    ) -> None:
        if not version or not _SEMVER_RE.match(version):
            raise ValueError(f"Invalid taxonomy version format: {version!r}")
        if not crops:
            raise ValueError("Taxonomy must declare at least one proposed crop taxon.")

        crop_map: dict[str, CropTaxon] = {}
        for crop in crops:
            if not _ID_RE.match(crop.crop_id):
                raise ValueError(f"Invalid crop_id: {crop.crop_id!r}")
            if crop.crop_id in crop_map:
                raise ValueError(f"Duplicate crop_id detected: {crop.crop_id!r}")
            if crop.status == TaxonStatus.PROPOSED_RESEARCH and crop.production_supported:
                raise ValueError(
                    f"Proposed crop {crop.crop_id!r} cannot be marked production_supported=True."
                )
            crop_map[crop.crop_id] = crop

        proposal_map: dict[str, DiseaseProposal] = {}
        for prop in proposals:
            if not _ID_RE.match(prop.disease_id):
                raise ValueError(f"Invalid disease_id: {prop.disease_id!r}")
            if prop.disease_id in proposal_map:
                raise ValueError(f"Duplicate disease_id detected: {prop.disease_id!r}")
            if prop.crop_id not in crop_map:
                raise ValueError(
                    f"Disease proposal {prop.disease_id!r} references unknown crop "
                    f"{prop.crop_id!r}."
                )
            if prop.status == TaxonStatus.PROPOSED_RESEARCH and prop.production_supported:
                raise ValueError(
                    f"Proposed class {prop.disease_id!r} cannot be marked "
                    "production_supported=True."
                )
            proposal_map[prop.disease_id] = prop

        self.version = version
        self.crops = crops
        self.proposals = proposals
        self.unknown_label = unknown_label
        self.unsupported_label = unsupported_label
        self._crop_map = crop_map
        self._proposal_map = proposal_map

    def resolve_crop(self, crop_id: str | None) -> CropTaxon:
        if not crop_id or not isinstance(crop_id, str):
            raise ValueError(f"Unsupported or missing crop identifier: {crop_id!r}")
        normalized = crop_id.strip().lower()
        taxon = self._crop_map.get(normalized)
        if taxon is None:
            raise ValueError(
                f"Unsupported crop {crop_id!r}. Proposed taxonomy scope: "
                f"{sorted(self._crop_map)}."
            )
        return taxon

    def labels_for_crop(self, crop_id: str) -> tuple[str, ...]:
        self.resolve_crop(crop_id)
        normalized = crop_id.strip().lower()
        return tuple(
            sorted(p.disease_id for p in self.proposals if p.crop_id == normalized)
        )

    def classify_label_status(
        self, crop_id: str | None, label_id: str | None
    ) -> LabelClassification:
        if not crop_id or crop_id.strip().lower() not in self._crop_map:
            return LabelClassification(
                status=self.unsupported_label,
                crop_id=crop_id,
                label_id=label_id or self.unknown_label,
                production_eligible=False,
                reason="Crop identifier is outside the proposed taxonomy scope.",
            )
        norm_crop = crop_id.strip().lower()
        if not label_id or not label_id.strip():
            return LabelClassification(
                status=self.unknown_label,
                crop_id=norm_crop,
                label_id=self.unknown_label,
                production_eligible=False,
                reason="Label identifier is missing.",
            )
        norm_label = label_id.strip().lower()
        if norm_label in {self.unknown_label.lower(), self.unsupported_label.lower()}:
            return LabelClassification(
                status=norm_label.upper(),
                crop_id=norm_crop,
                label_id=norm_label.upper(),
                production_eligible=False,
                reason="Explicit unknown/unsupported class requires human review.",
            )
        prop = self._proposal_map.get(norm_label)
        if prop is None or prop.crop_id != norm_crop:
            return LabelClassification(
                status=self.unknown_label,
                crop_id=norm_crop,
                label_id=self.unknown_label,
                production_eligible=False,
                reason="Label is not registered for the specified crop in this taxonomy.",
            )
        if prop.status == TaxonStatus.SCIENTIFICALLY_VALIDATED and prop.production_supported:
            return LabelClassification(
                status="KNOWN_VALIDATED",
                crop_id=norm_crop,
                label_id=prop.disease_id,
                production_eligible=True,
                reason="Validated taxon.",
            )
        return LabelClassification(
            status="KNOWN_PROPOSED",
            crop_id=norm_crop,
            label_id=prop.disease_id,
            production_eligible=False,
            reason="Proposed research category only; qualified pathologist validation pending.",
        )

    def check_taxonomy_compatibility(self, expected_version: str) -> None:
        if expected_version != self.version:
            raise ValueError(
                f"Taxonomy version mismatch: expected={expected_version!r}, "
                f"actual={self.version!r}."
            )

    def validate_production_readiness(
        self,
        *,
        evidence_by_disease_id: dict[str, ExpertValidationEvidence] | None = None,
    ) -> list[str]:
        """Return blocking reasons preventing production use of this taxonomy (empty = allowed)."""
        reasons: list[str] = []
        evidence_map = evidence_by_disease_id or {}

        for crop in self.crops:
            if crop.status != TaxonStatus.SCIENTIFICALLY_VALIDATED or not crop.production_supported:
                reasons.append(
                    f"Crop {crop.crop_id!r} remains {crop.status.value} "
                    "(not production validated)."
                )

        for prop in self.proposals:
            if prop.status != TaxonStatus.SCIENTIFICALLY_VALIDATED or not prop.production_supported:
                reasons.append(
                    f"Class {prop.disease_id!r} remains {prop.status.value} "
                    "(pathologist review required)."
                )
            ev = evidence_map.get(prop.disease_id)
            if ev is None:
                reasons.append(f"Class {prop.disease_id!r} lacks pathologist validation evidence.")
            elif ev.is_synthetic:
                reasons.append(
                    f"Class {prop.disease_id!r} uses synthetic validation evidence (rejected)."
                )
            elif (
                not ev.approved
                or not ev.reviewer_id.strip()
                or not ev.evidence_uri_or_ref.strip()
            ):
                reasons.append(
                    f"Class {prop.disease_id!r} has incomplete or unapproved expert review."
                )
            elif ev.taxonomy_version != self.version:
                reasons.append(
                    f"Class {prop.disease_id!r} review version {ev.taxonomy_version!r} "
                    f"does not match taxonomy {self.version!r}."
                )
        return reasons

    def supported_production_classes(self) -> tuple[str, ...]:
        """Return only classes that are both scientifically validated and production supported."""
        return tuple(
            sorted(
                p.disease_id
                for p in self.proposals
                if p.status == TaxonStatus.SCIENTIFICALLY_VALIDATED and p.production_supported
            )
        )


def build_default_proposed_taxonomy() -> TaxonomyRegistry:
    """Return initial proposed research taxonomy for maize, rice, and sorghum (OD-ML-01).

    Categories below are explicitly PROPOSED_RESEARCH synthetic placeholders for pipeline
    verification only — NOT validated agronomic disease mappings or treatment guidance.
    """
    crops = (
        CropTaxon(crop_id="maize", display_name="Maize (Proposed Research Scope)"),
        CropTaxon(crop_id="rice", display_name="Rice (Proposed Research Scope)"),
        CropTaxon(crop_id="sorghum", display_name="Sorghum (Proposed Research Scope)"),
    )
    proposals = (
        DiseaseProposal(
            disease_id="maize_proposed_healthy",
            crop_id="maize",
            display_name="Maize — Proposed Baseline Category A (Unvalidated)",
        ),
        DiseaseProposal(
            disease_id="maize_proposed_stress_a",
            crop_id="maize",
            display_name="Maize — Proposed Stress Category B (Unvalidated)",
        ),
        DiseaseProposal(
            disease_id="rice_proposed_healthy",
            crop_id="rice",
            display_name="Rice — Proposed Baseline Category A (Unvalidated)",
        ),
        DiseaseProposal(
            disease_id="rice_proposed_stress_a",
            crop_id="rice",
            display_name="Rice — Proposed Stress Category B (Unvalidated)",
        ),
        DiseaseProposal(
            disease_id="sorghum_proposed_healthy",
            crop_id="sorghum",
            display_name="Sorghum — Proposed Baseline Category A (Unvalidated)",
        ),
        DiseaseProposal(
            disease_id="sorghum_proposed_stress_a",
            crop_id="sorghum",
            display_name="Sorghum — Proposed Stress Category B (Unvalidated)",
        ),
    )
    return TaxonomyRegistry(
        version=DEFAULT_TAXONOMY_VERSION,
        crops=crops,
        proposals=proposals,
    )
