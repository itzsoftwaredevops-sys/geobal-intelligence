"""Calibration, uncertainty, synthetic robustness & subgroup evaluation (Phase 26E/26F).

All synthetic outputs are explicitly tagged SYNTHETIC_METRIC_ONLY / field_validated=False.
Production thresholds must remain unset/blocked until real scientific validation is approved.
"""

from __future__ import annotations

import io
import math
from dataclasses import dataclass
from typing import Any

from PIL import Image, ImageDraw, ImageFilter

from ml.evaluation.metrics import (
    EvaluationReport,
    compute_classification_metrics,
)
from ml.inference.quality import MAX_DIM_PX, assess_image_quality
from ml.taxonomy import TaxonomyRegistry, build_default_proposed_taxonomy

ECE_CONVENTION = "uniform_10_bins_l1"
BRIER_CONVENTION = "multiclass_sum_squared_error"


@dataclass(frozen=True)
class ReliabilityBin:
    bin_index: int
    lower: float
    upper: float
    count: int
    mean_confidence: float | None
    empirical_accuracy: float | None


@dataclass(frozen=True)
class ScientificEvaluationReport:
    base: EvaluationReport
    taxonomy_version: str
    ece_convention: str
    brier_convention: str
    reliability_bins: tuple[ReliabilityBin, ...]
    imbalance_ratio: float | None
    abstention_rate: float | None
    selective_coverage: float | None
    selective_error: float | None
    metric_classification: str = "SYNTHETIC_METRIC_ONLY"
    production_promotion_eligible: bool = False


@dataclass(frozen=True)
class UncertaintyThresholds:
    """Explicit thresholds; None forces fail-closed abstention (OD-ML-06/07)."""

    min_confidence: float | None = None
    max_entropy_ratio: float | None = None
    max_ood_distance: float | None = None


@dataclass(frozen=True)
class UncertaintyDecision:
    status: str  # PREDICTED | UNCERTAIN_HUMAN_REVIEW_REQUIRED | UNSUPPORTED_CROP_OR_LABEL | ...
    predicted_label: str | None
    confidence: float
    entropy_ratio: float
    flags: tuple[str, ...]
    human_review_required: bool
    human_reviewer_available: bool
    ood_limitation_note: str


@dataclass(frozen=True)
class SubgroupEvaluationRow:
    subgroup: str
    sample_count: int
    accuracy: float | None
    macro_f1: float | None
    status: str  # "EVALUATED_SYNTHETIC_ONLY" | "INSUFFICIENT_SAMPLES"


def _compute_reliability_bins(
    y_true: list[str],
    y_pred: list[str],
    y_probs: list[list[float]],
    *,
    num_bins: int = 10,
) -> tuple[ReliabilityBin, ...]:
    buckets: list[list[tuple[float, float]]] = [[] for _ in range(num_bins)]
    for actual, pred, probs in zip(y_true, y_pred, y_probs, strict=True):
        conf = max(0.0, min(1.0, max(probs)))
        acc = 1.0 if actual == pred else 0.0
        idx = min(num_bins - 1, int(conf * num_bins))
        buckets[idx].append((conf, acc))
    out: list[ReliabilityBin] = []
    for i, bucket in enumerate(buckets):
        lo = round(i / num_bins, 2)
        hi = round((i + 1) / num_bins, 2)
        if not bucket:
            out.append(ReliabilityBin(i, lo, hi, 0, None, None))
        else:
            mc = round(sum(c for c, _ in bucket) / len(bucket), 4)
            ea = round(sum(a for _, a in bucket) / len(bucket), 4)
            out.append(ReliabilityBin(i, lo, hi, len(bucket), mc, ea))
    return tuple(out)


def compute_scientific_evaluation_report(
    y_true: list[str],
    y_pred: list[str],
    labels: list[str],
    y_probs: list[list[float]] | None = None,
    *,
    taxonomy_version: str,
    confidence_abstention_threshold: float | None = None,
    metric_classification: str = "SYNTHETIC_METRIC_ONLY",
) -> ScientificEvaluationReport:
    """Compute documented scientific metrics including reliability bins and imbalance ratio."""
    base = compute_classification_metrics(y_true, y_pred, labels, y_probs=y_probs)
    supports = [m.support for m in base.per_class.values() if m.support > 0]
    imbalance: float | None = None
    if supports and min(supports) > 0:
        imbalance = round(max(supports) / min(supports), 4)

    rel_bins: tuple[ReliabilityBin, ...] = ()
    abstention_rate: float | None = None
    selective_coverage: float | None = None
    selective_error: float | None = None
    if y_probs is not None:
        rel_bins = _compute_reliability_bins(y_true, y_pred, y_probs, num_bins=10)
        if confidence_abstention_threshold is not None:
            if not (0.0 <= confidence_abstention_threshold <= 1.0):
                raise ValueError("confidence_abstention_threshold must be in [0.0, 1.0].")
            accepted = [
                (a, p)
                for a, p, probs in zip(y_true, y_pred, y_probs, strict=True)
                if max(probs) >= confidence_abstention_threshold
            ]
            n = len(y_true)
            selective_coverage = round(len(accepted) / n, 4)
            abstention_rate = round(1.0 - selective_coverage, 4)
            if accepted:
                errors = sum(1 for a, p in accepted if a != p)
                selective_error = round(errors / len(accepted), 4)

    return ScientificEvaluationReport(
        base=base,
        taxonomy_version=taxonomy_version,
        ece_convention=ECE_CONVENTION,
        brier_convention=BRIER_CONVENTION,
        reliability_bins=rel_bins,
        imbalance_ratio=imbalance,
        abstention_rate=abstention_rate,
        selective_coverage=selective_coverage,
        selective_error=selective_error,
        metric_classification=metric_classification,
        production_promotion_eligible=False,
    )


def _softmax_scaled(logits: list[float], temperature: float) -> list[float]:
    scaled = [z / temperature for z in logits]
    m = max(scaled)
    exps = [math.exp(s - m) for s in scaled]
    total = sum(exps)
    if not math.isfinite(total) or total <= 0.0:
        raise ValueError("Non-finite logits encountered during temperature scaling.")
    return [e / total for e in exps]


def fit_temperature_scaling(
    val_logits: list[list[float]],
    val_true: list[str],
    labels: list[str],
    *,
    partition_name: str = "val",
    forbidden_partitions: tuple[str, ...] = ("independent_test", "test"),
) -> dict[str, Any]:
    """Fit bounded temperature T in [0.25, 5.0] on calibration partition ONLY (SPLIT-08)."""
    if partition_name.strip().lower() in {p.lower() for p in forbidden_partitions}:
        raise ValueError(
            f"Temperature scaling on held-out partition {partition_name!r} is strictly prohibited."
        )
    if not val_logits or len(val_logits) != len(val_true):
        raise ValueError("val_logits and val_true must be non-empty lists of equal length.")
    label_to_idx = {lbl: idx for idx, lbl in enumerate(labels)}
    for row in val_logits:
        if len(row) != len(labels) or any(not math.isfinite(v) for v in row):
            raise ValueError("Invalid or non-finite logit row supplied.")

    best_t = 1.0
    best_nll = float("inf")
    grid = [0.25 + 0.25 * i for i in range(20)]  # 0.25 .. 5.00 deterministic grid
    for temp in grid:
        nll = 0.0
        for row, actual in zip(val_logits, val_true, strict=True):
            if actual not in label_to_idx:
                raise ValueError(f"Unknown calibration label: {actual!r}")
            probs = _softmax_scaled(row, temp)
            nll += -math.log(max(1e-12, probs[label_to_idx[actual]]))
        avg_nll = nll / len(val_true)
        if avg_nll < best_nll:
            best_nll = avg_nll
            best_t = temp

    return {
        "temperature": round(best_t, 4),
        "calibration_partition": partition_name,
        "calibration_nll": round(best_nll, 4),
        "synthetic_only": True,
        "real_world_calibration_verified": False,
    }


def evaluate_uncertainty_policy(
    probabilities: list[float],
    labels: list[str],
    *,
    crop_code: str | None,
    taxonomy: TaxonomyRegistry | None = None,
    thresholds: UncertaintyThresholds | None = None,
    ood_distance: float | None = None,
    human_reviewer_available: bool = False,
) -> UncertaintyDecision:
    """Fail-closed uncertainty, unsupported-crop & OOD-suspicion policy (UNC-01..06)."""
    tax = taxonomy or build_default_proposed_taxonomy()
    ood_note = (
        "Confidence and normalized entropy alone do NOT constitute comprehensive OOD detection."
    )
    if not crop_code or crop_code.strip().lower() not in {c.crop_id for c in tax.crops}:
        return UncertaintyDecision(
            status="UNSUPPORTED_CROP_OR_LABEL",
            predicted_label=None,
            confidence=0.0,
            entropy_ratio=1.0,
            flags=("UNSUPPORTED_CROP",),
            human_review_required=True,
            human_reviewer_available=human_reviewer_available,
            ood_limitation_note=ood_note,
        )

    if not probabilities or len(probabilities) != len(labels):
        return UncertaintyDecision(
            status="PREDICTION_UNAVAILABLE",
            predicted_label=None,
            confidence=0.0,
            entropy_ratio=1.0,
            flags=("INVALID_OUTPUT_SHAPE",),
            human_review_required=True,
            human_reviewer_available=human_reviewer_available,
            ood_limitation_note=ood_note,
        )
    if any((not math.isfinite(p) or p < 0.0) for p in probabilities):
        raise ValueError("Non-finite or negative probabilities rejected.")

    total = sum(probabilities)
    if total <= 0.0:
        return UncertaintyDecision(
            status="PREDICTION_UNAVAILABLE",
            predicted_label=None,
            confidence=0.0,
            entropy_ratio=1.0,
            flags=("ZERO_PROBABILITY_MASS",),
            human_review_required=True,
            human_reviewer_available=human_reviewer_available,
            ood_limitation_note=ood_note,
        )

    norm_probs = [p / total for p in probabilities]
    top_idx = max(range(len(norm_probs)), key=lambda i: norm_probs[i])
    top_prob = norm_probs[top_idx]
    entropy = (
        -sum(p * math.log(p) for p in norm_probs if p > 0.0) if len(norm_probs) > 1 else 0.0
    )
    entropy_ratio = entropy / math.log(len(norm_probs)) if len(norm_probs) > 1 else 0.0

    # UNC-04: missing thresholds fail closed
    if (
        thresholds is None
        or thresholds.min_confidence is None
        or thresholds.max_entropy_ratio is None
    ):
        return UncertaintyDecision(
            status="UNCERTAIN_HUMAN_REVIEW_REQUIRED",
            predicted_label=None,
            confidence=round(top_prob, 4),
            entropy_ratio=round(entropy_ratio, 4),
            flags=("THRESHOLDS_NOT_CONFIGURED",),
            human_review_required=True,
            human_reviewer_available=human_reviewer_available,
            ood_limitation_note=ood_note,
        )

    # UNC-05: invalid threshold ranges rejected explicitly
    if not (0.0 < thresholds.min_confidence <= 1.0):
        raise ValueError("min_confidence must be in (0.0, 1.0].")
    if not (0.0 <= thresholds.max_entropy_ratio <= 1.0):
        raise ValueError("max_entropy_ratio must be in [0.0, 1.0].")
    if thresholds.max_ood_distance is not None and (
        not math.isfinite(thresholds.max_ood_distance) or thresholds.max_ood_distance <= 0.0
    ):
        raise ValueError("max_ood_distance must be a finite positive float.")

    flags: list[str] = []
    if top_prob < thresholds.min_confidence:
        flags.append("LOW_CONFIDENCE")
    if entropy_ratio > thresholds.max_entropy_ratio:
        flags.append("HIGH_ENTROPY_OOD_SUSPICION")
    if (
        ood_distance is not None
        and thresholds.max_ood_distance is not None
        and ood_distance > thresholds.max_ood_distance
    ):
        flags.append("OOD_DISTANCE_EXCEEDED")

    if flags:
        return UncertaintyDecision(
            status="UNCERTAIN_HUMAN_REVIEW_REQUIRED",
            predicted_label=labels[top_idx],
            confidence=round(top_prob, 4),
            entropy_ratio=round(entropy_ratio, 4),
            flags=tuple(flags),
            human_review_required=True,
            human_reviewer_available=human_reviewer_available,
            ood_limitation_note=ood_note,
        )

    return UncertaintyDecision(
        status="PREDICTED",
        predicted_label=labels[top_idx],
        confidence=round(top_prob, 4),
        entropy_ratio=round(entropy_ratio, 4),
        flags=(),
        human_review_required=False,
        human_reviewer_available=human_reviewer_available,
        ood_limitation_note=ood_note,
    )


def _encode_image(img: Image.Image, fmt: str, *, quality: int = 85) -> bytes:
    buf = io.BytesIO()
    if fmt == "PNG":
        img.save(buf, format="PNG")
    elif fmt == "WEBP":
        img.save(buf, format="WEBP", quality=quality)
    else:
        img.save(buf, format="JPEG", quality=quality)
    return buf.getvalue()


def evaluate_synthetic_robustness() -> dict[str, Any]:
    """Run deterministic synthetic image-quality & hardening robustness scenarios (ROB-01..06)."""
    base = Image.new("RGB", (200, 200), color=(65, 130, 70))
    draw = ImageDraw.Draw(base)
    for x in range(0, 200, 10):
        draw.line([(x, 0), (x, 200)], fill=(215, 235, 195), width=2)

    valid_jpeg = _encode_image(base, "JPEG", quality=90)
    valid_png = _encode_image(base, "PNG")
    valid_webp = _encode_image(base, "WEBP", quality=90)
    low_jpeg = _encode_image(base, "JPEG", quality=15)
    blurred = _encode_image(base.filter(ImageFilter.GaussianBlur(radius=6)), "PNG")
    dark = _encode_image(Image.new("RGB", (200, 200), color=(10, 10, 10)), "PNG")
    bright = _encode_image(Image.new("RGB", (200, 200), color=(248, 248, 248)), "PNG")
    tiny = _encode_image(Image.new("RGB", (32, 32), color=(80, 140, 80)), "PNG")

    # Spoofed PNG magic header with JPEG body
    magic_mismatch = b"\x89PNG\r\n\x1a\n" + valid_jpeg
    corrupt_bytes = b"\xff\xd8\xff\xe0CORRUPT_BODY_DATA"
    truncated = valid_png[:24]

    # Animated GIF (unsupported format per existing magic-byte allowlist)
    anim_buf = io.BytesIO()
    frame1 = Image.new("RGB", (64, 64), color=(10, 100, 10))
    frame2 = Image.new("RGB", (64, 64), color=(100, 10, 10))
    frame1.save(anim_buf, format="GIF", save_all=True, append_images=[frame2], duration=100, loop=0)
    anim_gif = anim_buf.getvalue()

    # Oversized dimension test (> MAX_DIM_PX = 8192) using 1-bit palette PNG header
    oversized_png = _encode_image(Image.new("1", (MAX_DIM_PX + 1, 8)), "PNG")

    scenarios = {
        "valid_jpeg": assess_image_quality(valid_jpeg).quality_status,
        "valid_png": assess_image_quality(valid_png).quality_status,
        "valid_webp": assess_image_quality(valid_webp).quality_status,
        "low_quality_jpeg": assess_image_quality(low_jpeg).quality_status,
        "blurred": assess_image_quality(blurred).issues,
        "dark": assess_image_quality(dark).issues,
        "bright": assess_image_quality(bright).issues,
        "tiny_res": assess_image_quality(tiny).issues,
        "corrupt_bytes": assess_image_quality(corrupt_bytes).issues,
        "magic_mismatch": assess_image_quality(magic_mismatch).issues,
        "truncated": assess_image_quality(truncated).issues,
        "animated_gif": assess_image_quality(anim_gif).issues,
        "oversized_dim": assess_image_quality(oversized_png).issues,
    }
    return {
        "max_dim_px_enforced": MAX_DIM_PX,
        "scenarios": scenarios,
        "synthetic_robustness_only": True,
        "field_validated": False,
    }


def evaluate_subgroups(
    y_true: list[str],
    y_pred: list[str],
    labels: list[str],
    subgroup_values: list[str],
    *,
    min_samples_per_group: int = 5,
) -> list[SubgroupEvaluationRow]:
    """Compute fictional subgroup counts & insufficient-sample flags (ROB-07/08)."""
    if not (len(y_true) == len(y_pred) == len(subgroup_values)):
        raise ValueError("y_true, y_pred, and subgroup_values must have equal length.")
    if min_samples_per_group < 1:
        raise ValueError("min_samples_per_group must be >= 1.")

    grouped: dict[str, list[tuple[str, str]]] = {}
    for actual, pred, group in zip(y_true, y_pred, subgroup_values, strict=True):
        grouped.setdefault(str(group), []).append((actual, pred))

    rows: list[SubgroupEvaluationRow] = []
    for grp in sorted(grouped):
        items = grouped[grp]
        n = len(items)
        if n < min_samples_per_group:
            rows.append(SubgroupEvaluationRow(grp, n, None, None, "INSUFFICIENT_SAMPLES"))
        else:
            report = compute_classification_metrics(
                [a for a, _ in items], [p for _, p in items], labels
            )
            rows.append(
                SubgroupEvaluationRow(
                    grp, n, report.accuracy, report.macro_f1, "EVALUATED_SYNTHETIC_ONLY"
                )
            )
    return rows
