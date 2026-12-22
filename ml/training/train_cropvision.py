"""MobileNetV3 / EfficientNet training & ONNX export blueprint with governance pre-flight."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from ml.datasets.splitting import SplitManifest

SupportedArchitecture = Literal["mobilenet_v3_small", "efficientnet_b0"]
SupportedCrop = Literal["maize", "rice", "sorghum"]


class TrainingGateError(RuntimeError):
    """Raised when dataset license or anti-leakage prerequisites are not satisfied."""


class TrainingDependencyError(RuntimeError):
    """Raised when optional GPU/training packages are absent in the current environment."""


@dataclass(frozen=True)
class TrainingConfig:
    crop: SupportedCrop
    architecture: SupportedArchitecture = "mobilenet_v3_small"
    image_size_px: int = 224
    epochs: int = 25
    batch_size: int = 32
    learning_rate: float = 3e-4
    seed: int = 42


def run_training_preflight(
    *,
    license_verified: bool,
    split_manifest: SplitManifest,
    config: TrainingConfig,
) -> dict[str, object]:
    """Enforce license verification and zero-leakage split checks before training starts."""
    if not license_verified:
        raise TrainingGateError(
            "Dataset license has not been verified and approved. Training is blocked."
        )
    split_manifest.assert_zero_leakage()
    return {
        "crop": config.crop,
        "architecture": config.architecture,
        "split_strategy": split_manifest.strategy.value,
        "manifest_hash_sha256": split_manifest.manifest_hash_sha256,
        "train_count": len(split_manifest.train),
        "val_count": len(split_manifest.val),
        "independent_test_count": len(split_manifest.independent_test),
    }


def train_and_export_onnx(
    *,
    license_verified: bool,
    split_manifest: SplitManifest,
    config: TrainingConfig,
) -> dict[str, object]:
    """Execute pre-flight governance checks, then invoke optional PyTorch/MLflow training."""
    run_training_preflight(
        license_verified=license_verified,
        split_manifest=split_manifest,
        config=config,
    )
    try:
        import torch  # type: ignore[import-not-found]
        import torchvision  # type: ignore[import-not-found]
    except ImportError as exc:
        raise TrainingDependencyError(
            "Training dependencies (torch, torchvision, onnx, mlflow) are not installed. "
            "Install ml/requirements-train.txt on an approved Python 3.12 training environment."
        ) from exc

    _ = (torch, torchvision)
    raise NotImplementedError(
        "Dataset loader binds to approved local/cloud storage once a licensed dataset is mounted."
    )
