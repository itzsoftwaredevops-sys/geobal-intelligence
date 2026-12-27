"""Phase 26D/26E regression tests: TRAIN-01..08, EVAL-01..10, UNC-01..06."""

from __future__ import annotations

import math
from pathlib import Path

import pytest
from ml.datasets.governance import generate_synthetic_fixture_dataset
from ml.evaluation.calibration import (
    UncertaintyThresholds,
    compute_scientific_evaluation_report,
    evaluate_uncertainty_policy,
    fit_temperature_scaling,
)
from ml.evaluation.metrics import apply_confidence_policy, compute_classification_metrics
from ml.taxonomy import build_default_proposed_taxonomy
from ml.training.train_cropvision import (
    TrainingConfig,
    TrainingGateError,
    run_bounded_synthetic_training_smoke,
    validate_training_config,
)


def test_train01_to_train08_bounded_reproducible_synthetic_smoke(tmp_path: Path) -> None:
    manifest = generate_synthetic_fixture_dataset(tmp_path, crop_id="maize", num_groups=6, seed=42)

    # TRAIN-01: valid bounded CPU config
    cfg = TrainingConfig(
        crop="maize",
        architecture="mobilenet_v3_small",
        image_size_px=64,
        epochs=3,
        batch_size=4,
        learning_rate=1e-3,
        seed=42,
    )
    validate_training_config(cfg)

    # TRAIN-02 / TRAIN-04: invalid epoch/batch/lr/device/download flags rejected
    with pytest.raises(ValueError, match="epochs"):
        validate_training_config(TrainingConfig(crop="maize", epochs=0))
    with pytest.raises(ValueError, match="batch_size"):
        validate_training_config(TrainingConfig(crop="maize", batch_size=999))
    with pytest.raises(ValueError, match="learning_rate"):
        validate_training_config(TrainingConfig(crop="maize", learning_rate=math.nan))
    with pytest.raises(TrainingGateError, match="network downloads"):
        validate_training_config(TrainingConfig(crop="maize", allow_network_downloads=True))
    with pytest.raises(TrainingGateError, match="Pretrained"):
        validate_training_config(TrainingConfig(crop="maize", allow_pretrained_weights=True))

    # TRAIN-03 / TRAIN-05 / TRAIN-07 / TRAIN-08: deterministic synthetic smoke + lineage
    r1 = run_bounded_synthetic_training_smoke(manifest, tmp_path, cfg, experiment_id="syn-exp-1")
    r2 = run_bounded_synthetic_training_smoke(manifest, tmp_path, cfg, experiment_id="syn-exp-1")
    assert r1.train_loss_history == r2.train_loss_history
    assert r1.centroids == r2.centroids
    assert r1.synthetic_only is True
    assert r1.scientific_validity == "NOT_VERIFIED"
    assert r1.production_promotion_eligible is False
    assert r1.lineage["dataset_manifest_sha256"] == r2.lineage["dataset_manifest_sha256"]
    assert "python_version" in r1.environment


def test_eval01_to_eval10_metrics_calibration_and_invalid_outputs() -> None:
    labels = ["cls_a", "cls_b", "cls_c"]
    y_true = ["cls_a", "cls_a", "cls_a", "cls_b"]
    y_pred = ["cls_a", "cls_a", "cls_b", "cls_b"]
    y_probs = [
        [0.85, 0.10, 0.05],
        [0.75, 0.20, 0.05],
        [0.40, 0.55, 0.05],
        [0.10, 0.85, 0.05],
    ]

    # EVAL-01 / EVAL-02 / EVAL-03 / EVAL-04 / EVAL-09 / EVAL-10
    sci = compute_scientific_evaluation_report(
        y_true,
        y_pred,
        labels,
        y_probs=y_probs,
        taxonomy_version="0.1.0-proposed",
        confidence_abstention_threshold=0.60,
    )
    assert sci.base.confusion_matrix == [[2, 1, 0], [0, 1, 0], [0, 0, 0]]
    assert sci.base.accuracy == 0.75
    assert sci.base.per_class["cls_c"].support == 0
    assert sci.base.per_class["cls_c"].precision == 0.0
    assert sci.imbalance_ratio == 3.0
    assert sci.abstention_rate == 0.25
    assert sci.selective_coverage == 0.75
    assert sci.selective_error == 0.0
    assert len(sci.reliability_bins) == 10
    assert sci.metric_classification == "SYNTHETIC_METRIC_ONLY"
    assert sci.production_promotion_eligible is False

    # EVAL-05: empty evaluation rejected
    with pytest.raises(ValueError, match="non-empty"):
        compute_classification_metrics([], [], labels)

    # EVAL-06 / EVAL-07: invalid / non-finite probabilities rejected
    with pytest.raises(ValueError, match="Invalid probability"):
        compute_classification_metrics(
            ["cls_a"], ["cls_a"], labels, y_probs=[[1.5, -0.5, 0.0]]
        )
    with pytest.raises(ValueError, match="Invalid probability"):
        compute_classification_metrics(
            ["cls_a"], ["cls_a"], labels, y_probs=[[math.nan, 0.5, 0.5]]
        )
    with pytest.raises(ValueError, match="sum to 1.0"):
        compute_classification_metrics(
            ["cls_a"], ["cls_a"], labels, y_probs=[[0.2, 0.2, 0.2]]
        )
    with pytest.raises(ValueError, match="finite non-negative"):
        apply_confidence_policy([math.inf, 0.0], ["a", "b"])

    # EVAL-08 + SPLIT-08: temperature scaling refuses independent_test
    logits = [[2.0, 0.1, -1.0], [1.5, 0.2, -0.5], [0.1, 2.2, -0.8]]
    cal = fit_temperature_scaling(
        logits, ["cls_a", "cls_a", "cls_b"], labels, partition_name="val"
    )
    assert 0.25 <= cal["temperature"] <= 5.0
    assert cal["synthetic_only"] is True
    assert cal["real_world_calibration_verified"] is False
    with pytest.raises(ValueError, match="strictly prohibited"):
        fit_temperature_scaling(
            logits, ["cls_a", "cls_a", "cls_b"], labels, partition_name="independent_test"
        )


def test_unc01_to_unc06_fail_closed_uncertainty_and_human_review() -> None:
    tax = build_default_proposed_taxonomy()
    labels = list(tax.labels_for_crop("maize"))

    # UNC-01: unsupported crop rejected safely
    unsup = evaluate_uncertainty_policy([0.9, 0.1], labels, crop_code="cassava", taxonomy=tax)
    assert unsup.status == "UNSUPPORTED_CROP_OR_LABEL"
    assert unsup.human_review_required is True
    assert unsup.human_reviewer_available is False

    # UNC-04: missing thresholds fail closed
    no_thr = evaluate_uncertainty_policy([0.95, 0.05], labels, crop_code="maize", taxonomy=tax)
    assert no_thr.status == "UNCERTAIN_HUMAN_REVIEW_REQUIRED"
    assert "THRESHOLDS_NOT_CONFIGURED" in no_thr.flags
    assert no_thr.human_reviewer_available is False

    # UNC-05: invalid thresholds rejected
    with pytest.raises(ValueError, match="min_confidence"):
        evaluate_uncertainty_policy(
            [0.9, 0.1],
            labels,
            crop_code="maize",
            taxonomy=tax,
            thresholds=UncertaintyThresholds(min_confidence=0.0, max_entropy_ratio=0.8),
        )

    # UNC-02 / UNC-03 / UNC-06: low confidence and OOD suspicion route to human review
    thr = UncertaintyThresholds(min_confidence=0.80, max_entropy_ratio=0.75, max_ood_distance=2.0)
    low = evaluate_uncertainty_policy(
        [0.55, 0.45],
        labels,
        crop_code="maize",
        taxonomy=tax,
        thresholds=thr,
        ood_distance=3.5,
        human_reviewer_available=False,
    )
    assert low.status == "UNCERTAIN_HUMAN_REVIEW_REQUIRED"
    assert "LOW_CONFIDENCE" in low.flags
    assert "HIGH_ENTROPY_OOD_SUSPICION" in low.flags
    assert "OOD_DISTANCE_EXCEEDED" in low.flags
    assert low.human_review_required is True
    assert low.human_reviewer_available is False
    assert "NOT constitute comprehensive OOD" in low.ood_limitation_note
