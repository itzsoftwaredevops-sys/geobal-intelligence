#!/usr/bin/env python3
"""Phase 26 CI verification: synthetic CPU PyTorch->ONNX parity & fail-closed promotion gate.

Runs inside the existing Python 3.12 Linux ML CPU venv (/tmp/ml-venv) created from the
unchanged hash-pinned ml/requirements-train.lock. Performs NO network downloads, loads NO
pretrained weights, uses synthetic tensors only, and leaves production status NOT_TRAINED.
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def main() -> int:
    from ml.artifacts import validate_and_verify_artifact
    from ml.governance import (
        CROPVISION_PRODUCTION_MODEL_STATUS,
        PromotionEvidenceBundle,
        evaluate_scientific_promotion,
    )
    from ml.taxonomy import build_default_proposed_taxonomy
    from ml.training.train_cropvision import run_torch_onnx_synthetic_smoke

    tax = build_default_proposed_taxonomy()
    assert tax.supported_production_classes() == ()

    with tempfile.TemporaryDirectory(prefix="geobal_p26_ci_") as tmp_dir:
        work_dir = Path(tmp_dir)
        smoke = run_torch_onnx_synthetic_smoke(work_dir, seed=42)
        onnx_path = Path(smoke["onnx_path"])
        manifest_path = work_dir / "manifest.json"
        manifest_path.write_text(
            json.dumps(
                {
                    "artifact_id": "ci-syn-onnx-001",
                    "architecture_id": "synthetic_mlp_smoke",
                    "model_version": "0.1.0-ci-synthetic",
                    "artifact_format": "onnx",
                    "artifact_relative_path": onnx_path.name,
                    "artifact_size_bytes": smoke["artifact_size_bytes"],
                    "artifact_sha256": smoke["onnx_sha256"],
                    "trusted_manifest_ref": "ephemeral-ci-smoke",
                    "dataset_version": "0.1.0-synthetic",
                    "dataset_provenance_status": "AUTHORIZED_SYNTHETIC_ONLY",
                    "taxonomy_version": tax.version,
                    "training_config_id": "ci-cfg-smoke",
                    "training_run_id": "ci-run-smoke",
                    "evaluation_run_id": "ci-eval-smoke",
                    "evaluation_evidence_class": "SYNTHETIC_METRIC_ONLY",
                    "runtime_compatibility": "python3.12,cpu",
                    "is_synthetic": True,
                    "promotion_status": "BLOCKED",
                    "review_status": "UNREVIEWED",
                }
            ),
            encoding="utf-8",
        )

        # Synthetic artifact must be rejected for operational/production load
        rejected_prod = False
        try:
            validate_and_verify_artifact(
                manifest_path,
                smoke["onnx_sha256"],
                trusted_root=work_dir,
                expected_architecture="synthetic_mlp_smoke",
                expected_taxonomy_version=tax.version,
                allow_synthetic_for_test=False,
            )
        except ValueError:
            rejected_prod = True
        assert rejected_prod is True

        # Synthetic artifact verifies integrity in isolated test mode
        verified = validate_and_verify_artifact(
            manifest_path,
            smoke["onnx_sha256"],
            trusted_root=work_dir,
            expected_architecture="synthetic_mlp_smoke",
            expected_taxonomy_version=tax.version,
            allow_synthetic_for_test=True,
        )
        assert verified.is_synthetic is True

        decision = evaluate_scientific_promotion(PromotionEvidenceBundle(criteria_status={}))
        assert decision.approved is False
        assert decision.production_model_status == "NOT_TRAINED"

    print(f"PHASE26_TORCH_ONNX_MAX_ABS_DIFF={smoke['max_abs_diff']}")
    print("PHASE26_TORCH_ONNX_PARITY_VERIFIED=true")
    print("PHASE26_PROMOTION_GATE_REJECTED_SYNTHETIC=true")
    print(f"PHASE26_PRODUCTION_MODEL_STATUS={CROPVISION_PRODUCTION_MODEL_STATUS}")
    print("PHASE26_ML_CI_VERIFIED=true")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
