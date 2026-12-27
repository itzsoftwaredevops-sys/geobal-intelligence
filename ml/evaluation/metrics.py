"""Pure-Python scientific evaluation harness and model promotion gate checks."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ClassMetrics:
    precision: float
    recall: float
    f1: float
    support: int


@dataclass(frozen=True)
class EvaluationReport:
    sample_count: int
    accuracy: float
    macro_f1: float
    per_class: dict[str, ClassMetrics]
    confusion_matrix: list[list[int]]
    ece_calibration: float | None
    brier_score: float | None
    weighted_f1: float = 0.0
    balanced_accuracy: float = 0.0


@dataclass(frozen=True)
class ConfidenceDecision:
    status: str  # "PREDICTED" or "UNCERTAIN_HUMAN_REVIEW_REQUIRED"
    predicted_label: str | None
    confidence: float
    entropy_ratio: float
    uncertainty_flags: list[str]


def compute_classification_metrics(
    y_true: list[str],
    y_pred: list[str],
    labels: list[str],
    y_probs: list[list[float]] | None = None,
    *,
    num_ece_bins: int = 10,
) -> EvaluationReport:
    """Compute accuracy, per-class precision/recall/F1, Macro F1, confusion matrix, ECE, Brier."""
    if not y_true or len(y_true) != len(y_pred):
        raise ValueError("y_true and y_pred must be non-empty lists of equal length.")
    if not labels:
        raise ValueError("labels must be non-empty.")

    label_to_idx = {label: idx for idx, label in enumerate(labels)}
    n_classes = len(labels)
    matrix = [[0 for _ in range(n_classes)] for _ in range(n_classes)]

    correct = 0
    for actual, pred in zip(y_true, y_pred, strict=True):
        if actual not in label_to_idx or pred not in label_to_idx:
            raise ValueError(f"Unknown label encountered: actual={actual!r}, pred={pred!r}")
        matrix[label_to_idx[actual]][label_to_idx[pred]] += 1
        if actual == pred:
            correct += 1

    per_class: dict[str, ClassMetrics] = {}
    f1_sum = 0.0
    for idx, label in enumerate(labels):
        tp = matrix[idx][idx]
        row_sum = sum(matrix[idx])
        col_sum = sum(matrix[r][idx] for r in range(n_classes))
        precision = tp / col_sum if col_sum > 0 else 0.0
        recall = tp / row_sum if row_sum > 0 else 0.0
        f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
        per_class[label] = ClassMetrics(
            precision=round(precision, 4),
            recall=round(recall, 4),
            f1=round(f1, 4),
            support=row_sum,
        )
        f1_sum += f1

    n_samples = len(y_true)
    accuracy = round(correct / n_samples, 4)
    macro_f1 = round(f1_sum / n_classes, 4)
    weighted_f1 = round(sum(m.f1 * m.support for m in per_class.values()) / n_samples, 4)
    active_recalls = [m.recall for m in per_class.values() if m.support > 0]
    balanced_accuracy = (
        round(sum(active_recalls) / len(active_recalls), 4) if active_recalls else 0.0
    )

    ece: float | None = None
    brier: float | None = None
    if y_probs is not None:
        if len(y_probs) != n_samples or any(len(p) != n_classes for p in y_probs):
            raise ValueError("y_probs must have shape (len(y_true), len(labels)).")
        for row in y_probs:
            for val in row:
                if not math.isfinite(val) or val < 0.0 or val > 1.0:
                    raise ValueError(f"Invalid probability value encountered: {val!r}")
            prob_sum = math.fsum(row)
            if abs(prob_sum - 1.0) > 1e-2:
                raise ValueError(
                    f"Probability row must sum to 1.0 within tolerance; got {prob_sum:.4f}"
                )
        ece = _compute_ece(y_true, y_pred, y_probs, num_bins=num_ece_bins)
        brier = _compute_brier(y_true, y_probs, label_to_idx)

    return EvaluationReport(
        sample_count=n_samples,
        accuracy=accuracy,
        macro_f1=macro_f1,
        per_class=per_class,
        confusion_matrix=matrix,
        ece_calibration=ece,
        brier_score=brier,
        weighted_f1=weighted_f1,
        balanced_accuracy=balanced_accuracy,
    )


def _compute_ece(
    y_true: list[str],
    y_pred: list[str],
    y_probs: list[list[float]],
    *,
    num_bins: int,
) -> float:
    bins: list[list[tuple[float, float]]] = [[] for _ in range(num_bins)]
    for actual, pred, probs in zip(y_true, y_pred, y_probs, strict=True):
        conf = max(0.0, min(1.0, max(probs)))
        acc = 1.0 if actual == pred else 0.0
        bin_idx = min(num_bins - 1, int(conf * num_bins))
        bins[bin_idx].append((conf, acc))
    n = len(y_true)
    total = 0.0
    for bucket in bins:
        if not bucket:
            continue
        avg_conf = sum(c for c, _ in bucket) / len(bucket)
        avg_acc = sum(a for _, a in bucket) / len(bucket)
        total += (len(bucket) / n) * abs(avg_acc - avg_conf)
    return round(total, 4)


def _compute_brier(
    y_true: list[str],
    y_probs: list[list[float]],
    label_to_idx: dict[str, int],
) -> float:
    total = 0.0
    for actual, probs in zip(y_true, y_probs, strict=True):
        target_idx = label_to_idx[actual]
        total += sum(
            (p - (1.0 if i == target_idx else 0.0)) ** 2 for i, p in enumerate(probs)
        )
    return round(total / len(y_true), 4)


def apply_confidence_policy(
    probabilities: list[float],
    labels: list[str],
    *,
    confidence_threshold: float = 0.70,
    max_entropy_ratio: float = 0.80,
) -> ConfidenceDecision:
    """Apply calibrated confidence and normalized-entropy OOD rejection policy."""
    if not probabilities or len(probabilities) != len(labels):
        raise ValueError("probabilities and labels must be non-empty lists of equal length.")

    if any((not math.isfinite(p) or p < 0.0) for p in probabilities):
        raise ValueError("probabilities must be finite non-negative floats.")

    total = sum(probabilities)
    if total <= 0:
        return ConfidenceDecision(
            status="UNCERTAIN_HUMAN_REVIEW_REQUIRED",
            predicted_label=None,
            confidence=0.0,
            entropy_ratio=1.0,
            uncertainty_flags=["INVALID_DISTRIBUTION"],
        )
    norm_probs = [max(0.0, p) / total for p in probabilities]
    top_idx = max(range(len(norm_probs)), key=lambda i: norm_probs[i])
    top_prob = norm_probs[top_idx]

    if len(norm_probs) > 1:
        entropy = -sum(p * math.log(p) for p in norm_probs if p > 0)
        entropy_ratio = entropy / math.log(len(norm_probs))
    else:
        entropy_ratio = 0.0

    flags: list[str] = []
    if top_prob < confidence_threshold:
        flags.append("LOW_CONFIDENCE")
    if entropy_ratio > max_entropy_ratio:
        flags.append("HIGH_ENTROPY_OOD")

    if flags:
        return ConfidenceDecision(
            status="UNCERTAIN_HUMAN_REVIEW_REQUIRED",
            predicted_label=labels[top_idx],
            confidence=round(top_prob, 4),
            entropy_ratio=round(entropy_ratio, 4),
            uncertainty_flags=flags,
        )

    return ConfidenceDecision(
        status="PREDICTED",
        predicted_label=labels[top_idx],
        confidence=round(top_prob, 4),
        entropy_ratio=round(entropy_ratio, 4),
        uncertainty_flags=[],
    )


_VALID_STAGE_TRANSITIONS: dict[str, set[str]] = {
    "NOT_TRAINED": {"EXPERIMENT"},
    "EXPERIMENT": {"CANDIDATE", "ARCHIVED"},
    "CANDIDATE": {"STAGING", "ARCHIVED"},
    "STAGING": {"PRODUCTION", "ARCHIVED"},
    "PRODUCTION": {"ARCHIVED"},
    "ARCHIVED": set(),
}


def validate_promotion_gate(
    current_stage: str,
    target_stage: str,
    *,
    artifact_uri: str | None,
    onnx_sha256: str | None,
    eval_types_present: set[str],
    agronomist_signoff: bool,
) -> list[str]:
    """Return list of gate violation errors (empty list means promotion is allowed)."""
    errors: list[str] = []
    allowed_targets = _VALID_STAGE_TRANSITIONS.get(current_stage, set())
    if target_stage not in allowed_targets:
        errors.append(
            f"Invalid lifecycle transition from {current_stage} to {target_stage}. "
            f"Allowed: {sorted(allowed_targets)}"
        )
        return errors

    if target_stage == "CANDIDATE" and (
        not artifact_uri or not onnx_sha256 or len(onnx_sha256) != 64
    ):
        errors.append(
            "CANDIDATE promotion requires artifact_uri and valid 64-char onnx_sha256."
        )

    if target_stage == "STAGING" and "INDEPENDENT_TEST" not in eval_types_present:
        errors.append("STAGING promotion requires an INDEPENDENT_TEST evaluation run.")

    if target_stage == "PRODUCTION":
        if "INDEPENDENT_TEST" not in eval_types_present:
            errors.append("PRODUCTION promotion requires an INDEPENDENT_TEST evaluation run.")
        if "EXTERNAL_OOD" not in eval_types_present:
            errors.append("PRODUCTION promotion requires an EXTERNAL_OOD validation run.")
        if not agronomist_signoff:
            errors.append("PRODUCTION promotion requires written agronomist sign-off.")

    return errors


def report_to_json_dict(report: EvaluationReport) -> dict[str, Any]:
    return {
        label: {
            "precision": m.precision,
            "recall": m.recall,
            "f1": m.f1,
            "support": m.support,
        }
        for label, m in report.per_class.items()
    }
