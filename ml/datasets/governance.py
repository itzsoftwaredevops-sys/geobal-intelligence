"""Dataset governance, provenance, synthetic fixtures & leakage checks (Phase 26B/26C).

Note: Only exact content SHA-256 duplicate detection is implemented using standard-library
primitives. Perceptual / near-duplicate image hashing is NOT implemented or verified under
Phase 26 because no unauthorized image-similarity dependency is installed.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from ml.inference.quality import detect_allowed_image_format
from ml.taxonomy import TaxonomyRegistry, build_default_proposed_taxonomy

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_URL_PREFIXES = ("http://", "https://", "ftp://", "file://", "s3://", "gs://", "az://")
_ALLOWED_FORMATS = frozenset({"JPEG", "PNG", "WEBP"})
_MAX_METADATA_BYTES = 32 * 1024
_MAX_RECORD_BYTES = 20 * 1024 * 1024
NEAR_DUPLICATE_DETECTION_STATUS = "NOT_IMPLEMENTED_EXACT_SHA256_ONLY"


class DatasetAuthorizationStatus(StrEnum):
    AUTHORIZED_SYNTHETIC_ONLY = "AUTHORIZED_SYNTHETIC_ONLY"
    AUTHORIZED_LICENSED_FIELD = "AUTHORIZED_LICENSED_FIELD"
    UNVERIFIED = "UNVERIFIED"
    REJECTED = "REJECTED"


class SourceClassification(StrEnum):
    SYNTHETIC_PROCEDURAL = "SYNTHETIC_PROCEDURAL"
    EXTERNAL_FIELD = "EXTERNAL_FIELD"
    PARTNER_RESEARCH = "PARTNER_RESEARCH"


@dataclass(frozen=True)
class DatasetRecord:
    record_id: str
    relative_path: str
    content_sha256: str
    size_bytes: int
    image_format: str
    source_classification: SourceClassification
    provenance_ref: str
    authorization_status: DatasetAuthorizationStatus
    licensing_status: str
    consent_status: str
    annotation_status: str
    proposed_crop_label: str
    proposed_disease_label: str
    source_group: str
    geo_group: str
    temporal_group: str
    capture_metadata_class: str
    partition: str
    quality_status: str
    is_synthetic: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class DatasetManifest:
    dataset_id: str
    dataset_version: str
    taxonomy_version: str
    authorization_status: DatasetAuthorizationStatus
    is_synthetic_only: bool
    records: tuple[DatasetRecord, ...]
    near_duplicate_status: str = NEAR_DUPLICATE_DETECTION_STATUS


@dataclass(frozen=True)
class AnnotationRecord:
    record_id: str
    annotator_id: str
    crop_id: str
    label_id: str
    taxonomy_version: str
    is_synthetic: bool = True


@dataclass(frozen=True)
class AnnotationAgreementSummary:
    pair_count: int
    raw_agreement: float
    cohens_kappa: float | None
    disagreement_record_ids: tuple[str, ...]
    adjudication_required: bool
    synthetic_only: bool = True
    expert_validated: bool = False


def _is_unsafe_url(value: str) -> bool:
    low = value.strip().lower()
    return any(low.startswith(prefix) for prefix in _URL_PREFIXES)


def _resolve_safe_child_path(root_dir: Path, relative_path: str) -> Path:
    if not relative_path or not relative_path.strip():
        raise ValueError("Empty image path rejected.")
    if _is_unsafe_url(relative_path):
        raise ValueError(f"Unsafe external URL rejected in dataset manifest: {relative_path!r}")
    if "\\" in relative_path:
        raise ValueError(f"Backslash path rejected: {relative_path!r}")
    rel = Path(relative_path)
    if rel.is_absolute() or ".." in rel.parts:
        raise ValueError(f"Path traversal or absolute path rejected: {relative_path!r}")
    resolved_root = root_dir.resolve()
    candidate = resolved_root / rel
    if candidate.is_symlink():
        target = candidate.resolve()
        try:
            target.relative_to(resolved_root)
        except ValueError as exc:
            raise ValueError(
                f"Symlink escapes dataset root directory: {relative_path!r}"
            ) from exc
    resolved = candidate.resolve()
    try:
        resolved.relative_to(resolved_root)
    except ValueError as exc:
        raise ValueError(
            f"Resolved path escapes dataset root directory: {relative_path!r}"
        ) from exc
    return resolved


def validate_dataset_manifest(
    manifest: DatasetManifest,
    root_dir: Path,
    *,
    taxonomy: TaxonomyRegistry | None = None,
    allow_real_data: bool = False,
) -> list[str]:
    """Validate provenance, authorization, filesystem safety, digests, and format consistency.

    Returns a list of validated record IDs; raises ValueError on any violation (fail-closed).
    """
    tax = taxonomy or build_default_proposed_taxonomy()
    tax.check_taxonomy_compatibility(manifest.taxonomy_version)

    if not manifest.dataset_id.strip() or not manifest.dataset_version.strip():
        raise ValueError("dataset_id and dataset_version must be non-empty.")
    if manifest.authorization_status in {
        DatasetAuthorizationStatus.UNVERIFIED,
        DatasetAuthorizationStatus.REJECTED,
    }:
        raise ValueError(
            f"Dataset authorization status {manifest.authorization_status.value!r} is rejected."
        )
    if not allow_real_data and (
        not manifest.is_synthetic_only
        or manifest.authorization_status != DatasetAuthorizationStatus.AUTHORIZED_SYNTHETIC_ONLY
    ):
        raise ValueError(
            "Non-synthetic or real participant datasets are rejected under Phase 26 policy."
        )
    if not manifest.records:
        raise ValueError("Dataset manifest contains zero records.")

    seen_ids: set[str] = set()
    validated_ids: list[str] = []
    for rec in manifest.records:
        if not rec.record_id or not rec.record_id.strip():
            raise ValueError("Record is missing required record_id.")
        if rec.record_id in seen_ids:
            raise ValueError(f"Duplicate record_id rejected: {rec.record_id!r}")
        seen_ids.add(rec.record_id)

        if not rec.provenance_ref or not rec.provenance_ref.strip():
            raise ValueError(f"Record {rec.record_id!r} is missing required provenance_ref.")
        if _is_unsafe_url(rec.provenance_ref):
            raise ValueError(
                f"Record {rec.record_id!r} provenance_ref must not be an external URL."
            )
        if rec.authorization_status in {
            DatasetAuthorizationStatus.UNVERIFIED,
            DatasetAuthorizationStatus.REJECTED,
        }:
            raise ValueError(
                f"Record {rec.record_id!r} authorization status "
                f"{rec.authorization_status.value!r} is rejected."
            )
        if not allow_real_data and (
            not rec.is_synthetic
            or rec.source_classification != SourceClassification.SYNTHETIC_PROCEDURAL
            or rec.authorization_status != DatasetAuthorizationStatus.AUTHORIZED_SYNTHETIC_ONLY
        ):
            raise ValueError(
                f"Record {rec.record_id!r} violates synthetic-only Phase 26 dataset policy."
            )

        digest = rec.content_sha256.strip().lower()
        if not _SHA256_RE.match(digest):
            raise ValueError(f"Record {rec.record_id!r} has invalid SHA-256 digest.")

        fmt = rec.image_format.strip().upper()
        if fmt not in _ALLOWED_FORMATS:
            raise ValueError(f"Record {rec.record_id!r} has unsupported image format {fmt!r}.")
        if rec.size_bytes <= 0 or rec.size_bytes > _MAX_RECORD_BYTES:
            raise ValueError(f"Record {rec.record_id!r} has invalid size_bytes={rec.size_bytes}.")

        meta_bytes = len(json.dumps(rec.metadata, sort_keys=True).encode("utf-8"))
        if meta_bytes > _MAX_METADATA_BYTES:
            raise ValueError(
                f"Record {rec.record_id!r} metadata exceeds {_MAX_METADATA_BYTES} bytes."
            )

        label_info = tax.classify_label_status(
            rec.proposed_crop_label, rec.proposed_disease_label
        )
        if label_info.status in {tax.unknown_label, tax.unsupported_label}:
            raise ValueError(
                f"Record {rec.record_id!r} has invalid/unsupported taxonomy label: "
                f"{label_info.reason}"
            )

        resolved_path = _resolve_safe_child_path(root_dir, rec.relative_path)
        if not resolved_path.is_file():
            raise ValueError(f"Record {rec.record_id!r} image file not found.")
        raw = resolved_path.read_bytes()
        if len(raw) != rec.size_bytes:
            raise ValueError(
                f"Record {rec.record_id!r} size mismatch: manifest={rec.size_bytes}, "
                f"actual={len(raw)}."
            )
        actual_sha256 = hashlib.sha256(raw).hexdigest().lower()
        if actual_sha256 != digest:
            raise ValueError(
                f"Record {rec.record_id!r} SHA-256 digest mismatch against file content."
            )
        detected_fmt = detect_allowed_image_format(raw)
        if detected_fmt != fmt:
            raise ValueError(
                f"Record {rec.record_id!r} magic-byte format {detected_fmt!r} "
                f"does not match declared format {fmt!r}."
            )
        validated_ids.append(rec.record_id)

    return validated_ids


def validate_partition_integrity(
    records: tuple[DatasetRecord, ...] | list[DatasetRecord],
    *,
    require_group_metadata: bool = True,
) -> None:
    """Reject cross-split duplicates, protected-group leakage, and partition conflicts."""
    if not records:
        raise ValueError("Cannot validate partitions on an empty record list.")

    valid_partitions = {"train", "val", "independent_test"}
    record_partitions: dict[str, set[str]] = defaultdict(set)
    digest_partitions: dict[str, set[str]] = defaultdict(set)
    source_partitions: dict[str, set[str]] = defaultdict(set)
    geo_partitions: dict[str, set[str]] = defaultdict(set)
    temporal_partitions: dict[str, set[str]] = defaultdict(set)

    for rec in records:
        part = rec.partition.strip().lower()
        if part not in valid_partitions:
            raise ValueError(
                f"Record {rec.record_id!r} has invalid partition {rec.partition!r}. "
                f"Allowed: {sorted(valid_partitions)}."
            )
        if require_group_metadata and (
            not rec.source_group.strip()
            or not rec.geo_group.strip()
            or not rec.temporal_group.strip()
        ):
            raise ValueError(
                f"Record {rec.record_id!r} is missing required source/geo/temporal group metadata."
            )
        record_partitions[rec.record_id].add(part)
        digest_partitions[rec.content_sha256.lower().strip()].add(part)
        if rec.source_group.strip():
            source_partitions[rec.source_group.strip()].add(part)
        if rec.geo_group.strip():
            geo_partitions[rec.geo_group.strip()].add(part)
        if rec.temporal_group.strip():
            temporal_partitions[rec.temporal_group.strip()].add(part)

    for rec_id, parts in record_partitions.items():
        if len(parts) > 1:
            raise ValueError(
                f"Conflicting explicit partition assignment for record {rec_id!r}: {sorted(parts)}"
            )
    for digest, parts in digest_partitions.items():
        if len(parts) > 1:
            raise ValueError(
                f"Exact duplicate content digest {digest[:12]} crosses partitions: {sorted(parts)}"
            )
    for label, mapping in (
        ("source_group", source_partitions),
        ("geo_group", geo_partitions),
        ("temporal_group", temporal_partitions),
    ):
        for group_val, parts in mapping.items():
            if len(parts) > 1:
                raise ValueError(
                    f"Protected {label} leakage detected for {group_val!r}: {sorted(parts)}"
                )


def validate_annotation_records(
    records: list[AnnotationRecord] | tuple[AnnotationRecord, ...],
    taxonomy: TaxonomyRegistry,
) -> None:
    """Validate annotation schema, taxonomy compatibility, and crop/label membership."""
    if not records:
        raise ValueError("Annotation record list must not be empty.")
    for ann in records:
        if not ann.record_id.strip() or not ann.annotator_id.strip():
            raise ValueError("Annotation record requires non-empty record_id and annotator_id.")
        taxonomy.check_taxonomy_compatibility(ann.taxonomy_version)
        info = taxonomy.classify_label_status(ann.crop_id, ann.label_id)
        if info.status in {taxonomy.unknown_label, taxonomy.unsupported_label}:
            raise ValueError(
                f"Invalid annotation label for record {ann.record_id!r}: {info.reason}"
            )


def compute_synthetic_inter_annotator_agreement(
    records: list[AnnotationRecord] | tuple[AnnotationRecord, ...],
) -> AnnotationAgreementSummary:
    """Compute pairwise synthetic inter-annotator agreement (NOT genuine expert agreement)."""
    by_record: dict[str, list[AnnotationRecord]] = defaultdict(list)
    for rec in records:
        by_record[rec.record_id].append(rec)

    pairs: list[tuple[str, str]] = []
    disagreements: list[str] = []
    for rec_id in sorted(by_record):
        anns = sorted(by_record[rec_id], key=lambda a: a.annotator_id)
        if len(anns) < 2:
            continue
        labels = [a.label_id for a in anns]
        if len(set(labels)) > 1:
            disagreements.append(rec_id)
        for i in range(len(anns)):
            for j in range(i + 1, len(anns)):
                pairs.append((anns[i].label_id, anns[j].label_id))

    if not pairs:
        return AnnotationAgreementSummary(
            pair_count=0,
            raw_agreement=0.0,
            cohens_kappa=None,
            disagreement_record_ids=tuple(disagreements),
            adjudication_required=bool(disagreements),
            synthetic_only=True,
            expert_validated=False,
        )

    n = len(pairs)
    po = sum(1 for a, b in pairs if a == b) / n
    c1 = Counter(a for a, _ in pairs)
    c2 = Counter(b for _, b in pairs)
    pe = sum((c1[k] / n) * (c2[k] / n) for k in set(c1) | set(c2))
    kappa: float | None = None
    if pe < 1.0:
        kappa = round((po - pe) / (1.0 - pe), 4)
    return AnnotationAgreementSummary(
        pair_count=n,
        raw_agreement=round(po, 4),
        cohens_kappa=kappa,
        disagreement_record_ids=tuple(disagreements),
        adjudication_required=bool(disagreements),
        synthetic_only=True,
        expert_validated=False,
    )


def generate_synthetic_fixture_dataset(
    root_dir: Path,
    *,
    crop_id: str = "maize",
    num_groups: int = 6,
    samples_per_group: int = 2,
    seed: int = 42,
    image_size_px: int = 64,
) -> DatasetManifest:
    """Procedurally generate bounded synthetic RGB fixtures with fictional group identifiers."""
    taxonomy = build_default_proposed_taxonomy()
    labels = taxonomy.labels_for_crop(crop_id)
    if len(labels) < 2:
        raise ValueError(f"Crop {crop_id!r} requires at least two proposed synthetic labels.")
    if num_groups < 3 or samples_per_group < 1:
        raise ValueError("num_groups must be >= 3 and samples_per_group >= 1.")
    if image_size_px < 16 or image_size_px > 256:
        raise ValueError("Synthetic fixture image_size_px must be within [16, 256].")

    img_dir = root_dir / "images"
    img_dir.mkdir(parents=True, exist_ok=True)
    records: list[DatasetRecord] = []
    partitions = ["train"] * max(1, num_groups - 2) + ["val", "independent_test"]

    for g_idx in range(num_groups):
        part = partitions[g_idx]
        lbl_idx = g_idx % len(labels)
        disease_label = labels[lbl_idx]
        fmt = ("PNG", "JPEG", "WEBP")[(g_idx + seed) % 3]
        ext = {"PNG": "png", "JPEG": "jpg", "WEBP": "webp"}[fmt]

        for s_idx in range(samples_per_group):
            rec_id = f"syn-{crop_id}-g{g_idx:02d}-s{s_idx:02d}"
            # Distinct visual pattern per class + per-sample variation so SHA-256 stays unique.
            base_r = 40 + lbl_idx * 120 + (g_idx * 7 + s_idx * 3 + seed) % 30
            base_g = 150 - lbl_idx * 60 + (g_idx * 5 + s_idx * 11) % 25
            base_b = 50 + (g_idx * 13 + s_idx * 17) % 40
            img = Image.new("RGB", (image_size_px, image_size_px), color=(base_r, base_g, base_b))
            draw = ImageDraw.Draw(img)
            stripe_color = (220, 220, 220) if lbl_idx == 0 else (30, 30, 30)
            offset = (g_idx * 5 + s_idx * 3) % max(4, image_size_px // 4)
            for pos in range(offset, image_size_px, 8):
                draw.line([(pos, 0), (pos, image_size_px)], fill=stripe_color, width=1)
            buf = io.BytesIO()
            if fmt == "JPEG":
                img.save(buf, format="JPEG", quality=90)
            elif fmt == "WEBP":
                img.save(buf, format="WEBP", quality=90)
            else:
                img.save(buf, format="PNG")
            raw = buf.getvalue()
            rel_path = f"images/{rec_id}.{ext}"
            (root_dir / rel_path).write_bytes(raw)
            digest = hashlib.sha256(raw).hexdigest().lower()

            records.append(
                DatasetRecord(
                    record_id=rec_id,
                    relative_path=rel_path,
                    content_sha256=digest,
                    size_bytes=len(raw),
                    image_format=fmt,
                    source_classification=SourceClassification.SYNTHETIC_PROCEDURAL,
                    provenance_ref=f"synthetic-procedural-seed-{seed}",
                    authorization_status=DatasetAuthorizationStatus.AUTHORIZED_SYNTHETIC_ONLY,
                    licensing_status="SYNTHETIC_INTERNAL_TEST_ONLY",
                    consent_status="NOT_APPLICABLE_SYNTHETIC",
                    annotation_status="SYNTHETIC_UNVALIDATED",
                    proposed_crop_label=crop_id,
                    proposed_disease_label=disease_label,
                    source_group=f"syn-src-{g_idx:02d}",
                    geo_group=f"syn-geo-{g_idx:02d}",
                    temporal_group=f"syn-time-{g_idx:02d}",
                    capture_metadata_class="SYNTHETIC_FICTIONAL",
                    partition=part,
                    quality_status="SYNTHETIC_GENERATED",
                    is_synthetic=True,
                    metadata={
                        "device_group": f"syn-dev-{s_idx % 2}",
                        "lighting_group": "syn-bright" if s_idx % 2 == 0 else "syn-dim",
                        "region_group": f"syn-region-{g_idx % 2}",
                        "fictional": True,
                    },
                )
            )

    return DatasetManifest(
        dataset_id=f"syn-{crop_id}-fixture-v1",
        dataset_version="0.1.0-synthetic",
        taxonomy_version=taxonomy.version,
        authorization_status=DatasetAuthorizationStatus.AUTHORIZED_SYNTHETIC_ONLY,
        is_synthetic_only=True,
        records=tuple(records),
    )
