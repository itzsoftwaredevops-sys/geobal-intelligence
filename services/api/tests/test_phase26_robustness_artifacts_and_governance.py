"""Phase 26F/26G/26H/26I/26J tests: ROB-01..08, ART-01..10, GOV-01..10, E2E-26."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from ml.artifacts import (
    compute_manifest_hmac,
    run_synthetic_cpu_benchmark,
    validate_and_verify_artifact,
)
from ml.datasets.governance import (
    generate_synthetic_fixture_dataset,
    validate_dataset_manifest,
    validate_partition_integrity,
)
from ml.evaluation.calibration import (
    compute_scientific_evaluation_report,
    evaluate_subgroups,
    evaluate_synthetic_robustness,
)
from ml.governance import (
    CROPVISION_PRODUCTION_MODEL_STATUS,
    OPERATIONAL_BLOCKERS_OPEN,
    REQUIRED_PROMOTION_CRITERIA,
    PromotionEvidenceBundle,
    build_drift_monitoring_contract,
    build_rollback_policy,
    evaluate_scientific_promotion,
)
from ml.inference.engine import OnnxRuntimeInferenceBackend
from ml.taxonomy import build_default_proposed_taxonomy
from ml.training.train_cropvision import TrainingConfig, run_bounded_synthetic_training_smoke


def _write_manifest(
    root: Path,
    artifact_name: str,
    artifact_bytes: bytes,
    *,
    is_synthetic: bool = True,
    architecture_id: str = "mobilenet_v3_small",
    taxonomy_version: str = "0.1.0-proposed",
    artifact_format: str = "onnx",
    hmac_key: bytes | None = None,
) -> tuple[Path, str]:
    art_path = root / artifact_name
    art_path.write_bytes(artifact_bytes)
    digest = hashlib.sha256(artifact_bytes).hexdigest().lower()
    payload: dict[str, object] = {
        "artifact_id": "art-syn-001",
        "architecture_id": architecture_id,
        "model_version": "0.1.0-syn",
        "artifact_format": artifact_format,
        "artifact_relative_path": artifact_name,
        "artifact_size_bytes": len(artifact_bytes),
        "artifact_sha256": digest,
        "trusted_manifest_ref": "local-test-ref",
        "dataset_version": "0.1.0-synthetic",
        "dataset_provenance_status": "AUTHORIZED_SYNTHETIC_ONLY",
        "taxonomy_version": taxonomy_version,
        "training_config_id": "cfg-syn-1",
        "training_run_id": "run-syn-1",
        "evaluation_run_id": "eval-syn-1",
        "evaluation_evidence_class": "SYNTHETIC_METRIC_ONLY",
        "runtime_compatibility": "python>=3.12,cpu",
        "is_synthetic": is_synthetic,
        "promotion_status": "BLOCKED",
        "review_status": "UNREVIEWED",
    }
    if hmac_key is not None:
        payload["hmac_signature_hex"] = compute_manifest_hmac(digest.encode("ascii"), hmac_key)
    man_path = root / "manifest.json"
    man_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return man_path, digest


def test_rob01_to_rob08_synthetic_robustness_and_subgroup_insufficiency() -> None:
    rob = evaluate_synthetic_robustness()
    assert rob["max_dim_px_enforced"] == 8192
    assert rob["synthetic_robustness_only"] is True
    assert rob["field_validated"] is False
    sc = rob["scenarios"]
    assert sc["valid_jpeg"] == "PASSED"
    assert sc["valid_png"] == "PASSED"
    assert sc["valid_webp"] == "PASSED"
    assert "UNREADABLE_IMAGE" in sc["corrupt_bytes"]
    assert bool(set(sc["magic_mismatch"]) & {"UNSUPPORTED_IMAGE_FORMAT", "UNREADABLE_IMAGE"})
    assert "UNSUPPORTED_IMAGE_FORMAT" in sc["animated_gif"]
    assert "IMAGE_TOO_LARGE" in sc["oversized_dim"]

    rows = evaluate_subgroups(
        y_true=["a", "a", "b", "b", "b", "a"],
        y_pred=["a", "b", "b", "b", "b", "a"],
        labels=["a", "b"],
        subgroup_values=["syn-bright"] * 5 + ["syn-dark"],
        min_samples_per_group=5,
    )
    by_name = {r.subgroup: r for r in rows}
    assert by_name["syn-bright"].status == "EVALUATED_SYNTHETIC_ONLY"
    assert by_name["syn-dark"].status == "INSUFFICIENT_SAMPLES"
    assert by_name["syn-dark"].accuracy is None


def test_art01_to_art10_artifact_integrity_bounds_and_safety(tmp_path: Path) -> None:
    key = b"synthetic-hmac-key-for-unit-test-only"
    man, digest = _write_manifest(tmp_path, "model.onnx", b"FAKE_ONNX_BYTES_ONLY", hmac_key=key)

    # ART-01: valid manifest + trusted digest + HMAC passes in test mode
    verified = validate_and_verify_artifact(
        man,
        digest,
        trusted_root=tmp_path,
        expected_architecture="mobilenet_v3_small",
        expected_taxonomy_version="0.1.0-proposed",
        allow_synthetic_for_test=True,
        hmac_key=key,
    )
    assert verified.authenticity_note == "SHA256_INTEGRITY_ONLY_NOT_PUBLISHER_AUTHENTICITY"

    # ART-10: synthetic artifact rejected when allow_synthetic_for_test=False
    with pytest.raises(ValueError, match="Synthetic artifacts"):
        validate_and_verify_artifact(
            man,
            digest,
            trusted_root=tmp_path,
            expected_architecture="mobilenet_v3_small",
            expected_taxonomy_version="0.1.0-proposed",
            allow_synthetic_for_test=False,
        )

    # ART-02: modified artifact rejected
    (tmp_path / "model.onnx").write_bytes(b"TAMPERED_ONNX_BYTES!")
    with pytest.raises(ValueError, match="integrity verification failed"):
        validate_and_verify_artifact(
            man,
            digest,
            trusted_root=tmp_path,
            expected_architecture="mobilenet_v3_small",
            expected_taxonomy_version="0.1.0-proposed",
            allow_synthetic_for_test=True,
        )

    # ART-03: invalid manifest JSON / missing field rejected
    bad_man = tmp_path / "bad.json"
    bad_man.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="missing required fields"):
        validate_and_verify_artifact(
            bad_man,
            digest,
            trusted_root=tmp_path,
            expected_architecture="mobilenet_v3_small",
            expected_taxonomy_version="0.1.0-proposed",
            allow_synthetic_for_test=True,
        )

    # ART-04 / ART-09: unsupported/unsafe format and extension rejected
    bad_fmt_man, bad_fmt_dig = _write_manifest(
        tmp_path, "model.pkl", b"dummy", artifact_format="legacy_obj"
    )
    with pytest.raises(ValueError, match="Unsupported or unsafe"):
        validate_and_verify_artifact(
            bad_fmt_man,
            bad_fmt_dig,
            trusted_root=tmp_path,
            expected_architecture="mobilenet_v3_small",
            expected_taxonomy_version="0.1.0-proposed",
            allow_synthetic_for_test=True,
        )
    bad_ext_man, bad_ext_dig = _write_manifest(
        tmp_path, "model.pt", b"dummy", artifact_format="onnx"
    )
    with pytest.raises(ValueError, match="Unsafe deserialization"):
        validate_and_verify_artifact(
            bad_ext_man,
            bad_ext_dig,
            trusted_root=tmp_path,
            expected_architecture="mobilenet_v3_small",
            expected_taxonomy_version="0.1.0-proposed",
            allow_synthetic_for_test=True,
        )

    # ART-05: oversized artifact rejected
    ok_man, ok_dig = _write_manifest(tmp_path, "ok.onnx", b"0123456789")
    with pytest.raises(ValueError, match="exceeds allowed bound"):
        validate_and_verify_artifact(
            ok_man,
            ok_dig,
            trusted_root=tmp_path,
            expected_architecture="mobilenet_v3_small",
            expected_taxonomy_version="0.1.0-proposed",
            max_artifact_bytes=4,
            allow_synthetic_for_test=True,
        )

    # ART-06: path traversal rejected
    trav_data = json.loads(ok_man.read_text(encoding="utf-8"))
    trav_data["artifact_relative_path"] = "../escape.onnx"
    ok_man.write_text(json.dumps(trav_data), encoding="utf-8")
    with pytest.raises(ValueError, match="traversal"):
        validate_and_verify_artifact(
            ok_man,
            ok_dig,
            trusted_root=tmp_path,
            expected_architecture="mobilenet_v3_small",
            expected_taxonomy_version="0.1.0-proposed",
            allow_synthetic_for_test=True,
        )

    # ART-07 / ART-08: architecture & taxonomy mismatch rejected
    ok_man, ok_dig = _write_manifest(tmp_path, "m2.onnx", b"abc", architecture_id="other_arch")
    with pytest.raises(ValueError, match="Architecture incompatibility"):
        validate_and_verify_artifact(
            ok_man,
            ok_dig,
            trusted_root=tmp_path,
            expected_architecture="mobilenet_v3_small",
            expected_taxonomy_version="0.1.0-proposed",
            allow_synthetic_for_test=True,
        )
    ok_man, ok_dig = _write_manifest(tmp_path, "m3.onnx", b"abc", taxonomy_version="9.9.9")
    with pytest.raises(ValueError, match="Taxonomy incompatibility"):
        validate_and_verify_artifact(
            ok_man,
            ok_dig,
            trusted_root=tmp_path,
            expected_architecture="mobilenet_v3_small",
            expected_taxonomy_version="0.1.0-proposed",
            allow_synthetic_for_test=True,
        )

    # OnnxRuntimeInferenceBackend bounded integrity check
    backend = OnnxRuntimeInferenceBackend(
        tmp_path / "m3.onnx", ok_dig, "0.1.0-syn", ["a", "b"], max_artifact_bytes=1024
    )
    assert backend.verify_artifact_integrity() == (True, "ok")
    backend_small = OnnxRuntimeInferenceBackend(
        tmp_path / "m3.onnx", ok_dig, "0.1.0-syn", ["a", "b"], max_artifact_bytes=1
    )
    assert backend_small.verify_artifact_integrity()[0] is False


def test_gov01_to_gov10_benchmark_and_isolated_e2e26_lifecycle(tmp_path: Path) -> None:
    # 26H: bounded synthetic CPU benchmark
    bench = run_synthetic_cpu_benchmark(sample_count=3, warmup_count=1)
    assert bench["sample_count"] == 3
    assert "SYNTHETIC_CPU_ONLY_NOT_PRODUCTION_CAPACITY" in bench["limitations"]

    # 26J: Full isolated synthetic lifecycle -> promotion rejected -> NOT_TRAINED preserved
    tax = build_default_proposed_taxonomy()
    manifest = generate_synthetic_fixture_dataset(tmp_path, crop_id="sorghum", num_groups=6, seed=7)
    validate_dataset_manifest(manifest, tmp_path, taxonomy=tax, allow_real_data=False)
    validate_partition_integrity(manifest.records, require_group_metadata=True)
    train_res = run_bounded_synthetic_training_smoke(
        manifest, tmp_path, TrainingConfig(crop="sorghum", epochs=2), experiment_id="e2e26-syn"
    )
    eval_rep = compute_scientific_evaluation_report(
        train_res.val_true,
        train_res.val_predictions,
        list(train_res.labels),
        y_probs=train_res.val_probabilities,
        taxonomy_version=tax.version,
    )
    assert eval_rep.metric_classification == "SYNTHETIC_METRIC_ONLY"
    assert eval_rep.production_promotion_eligible is False

    # GOV-01..GOV-10: fail-closed promotion gate rejects all incomplete/synthetic/hold bundles
    all_true = dict.fromkeys(REQUIRED_PROMOTION_CRITERIA, True)
    decision = evaluate_scientific_promotion(
        PromotionEvidenceBundle(
            criteria_status=all_true,
            is_synthetic_only=True,
            evaluation_evidence_class="SYNTHETIC_METRIC_ONLY",
            artifact_integrity_valid=True,
            artifact_authenticity_verified=False,
            evaluation_valid=False,
            sec_001_hold_active=True,
            operational_blockers_open=OPERATIONAL_BLOCKERS_OPEN,
            expert_approval_present=False,
            owner_authorization_present=False,
        )
    )
    assert decision.approved is False
    assert decision.status == "BLOCKED"
    assert decision.production_model_status == CROPVISION_PRODUCTION_MODEL_STATUS == "NOT_TRAINED"
    assert decision.deployment_authorized is False
    assert decision.operational_authorization_produced is False
    assert any("GOV-04" in r for r in decision.blocking_reasons)
    assert any("GOV-05" in r for r in decision.blocking_reasons)
    assert any("GOV-06" in r for r in decision.blocking_reasons)
    assert any("GOV-02" in r for r in decision.blocking_reasons)
    assert any("GOV-03" in r for r in decision.blocking_reasons)
    assert any("GOV-07" in r for r in decision.blocking_reasons)
    assert any("GOV-09" in r for r in decision.blocking_reasons)

    drift = build_drift_monitoring_contract()
    rollback = build_rollback_policy()
    assert drift["auto_retrain_enabled"] is False
    assert drift["feedback_collection_active"] is False
    assert rollback["unknown_model_version_behavior"] == "FAIL_CLOSED_MODEL_UNAVAILABLE"
