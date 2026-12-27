"""MobileNetV3 / EfficientNet training & ONNX export blueprint with governance pre-flight."""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import math
import platform
import random
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from ml.datasets.governance import (
    DatasetManifest,
    validate_dataset_manifest,
    validate_partition_integrity,
)
from ml.datasets.splitting import SplitManifest

SupportedArchitecture = Literal["mobilenet_v3_small", "efficientnet_b0"]
SupportedCrop = Literal["maize", "rice", "sorghum"]
_MAX_SYNTHETIC_EPOCHS = 50
_MAX_SYNTHETIC_BATCH_SIZE = 128
_MAX_SYNTHETIC_IMAGE_SIZE_PX = 512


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
    device: Literal["cpu"] = "cpu"
    allow_network_downloads: bool = False
    allow_pretrained_weights: bool = False


@dataclass(frozen=True)
class SyntheticTrainingResult:
    experiment_id: str
    crop: str
    architecture: str
    labels: tuple[str, ...]
    seed: int
    epochs_executed: int
    train_count: int
    val_count: int
    test_count: int
    centroids: dict[str, list[float]]
    train_loss_history: list[float]
    val_predictions: list[str]
    val_true: list[str]
    val_probabilities: list[list[float]]
    lineage: dict[str, Any]
    environment: dict[str, Any]
    synthetic_only: bool = True
    scientific_validity: str = "NOT_VERIFIED"
    production_promotion_eligible: bool = False


def validate_training_config(config: TrainingConfig) -> None:
    """Validate bounded, CPU-only, offline, deterministic training configuration (TRAIN-01..04)."""
    if config.device != "cpu":
        raise TrainingGateError(f"Only CPU device is authorized in Phase 26; got {config.device!r}")
    if config.allow_network_downloads:
        raise TrainingGateError("Automatic network downloads are strictly prohibited.")
    if config.allow_pretrained_weights:
        raise TrainingGateError("Pretrained weight downloads are strictly prohibited.")
    if (
        isinstance(config.epochs, bool)
        or config.epochs < 1
        or config.epochs > _MAX_SYNTHETIC_EPOCHS
    ):
        raise ValueError(f"epochs must be within [1, {_MAX_SYNTHETIC_EPOCHS}].")
    if (
        isinstance(config.batch_size, bool)
        or config.batch_size < 1
        or config.batch_size > _MAX_SYNTHETIC_BATCH_SIZE
    ):
        raise ValueError(f"batch_size must be within [1, {_MAX_SYNTHETIC_BATCH_SIZE}].")
    if (
        isinstance(config.image_size_px, bool)
        or config.image_size_px < 16
        or config.image_size_px > _MAX_SYNTHETIC_IMAGE_SIZE_PX
    ):
        raise ValueError(f"image_size_px must be within [16, {_MAX_SYNTHETIC_IMAGE_SIZE_PX}].")
    if (
        not isinstance(config.learning_rate, (int, float))
        or isinstance(config.learning_rate, bool)
        or not math.isfinite(config.learning_rate)
        or config.learning_rate <= 0.0
    ):
        raise ValueError("learning_rate must be a finite positive float.")
    if isinstance(config.seed, bool) or not isinstance(config.seed, int) or config.seed < 0:
        raise ValueError("seed must be a non-negative integer.")


def capture_training_environment(*, seed: int) -> dict[str, Any]:
    """Capture reproducible runtime metadata without failing on absent optional packages."""
    packages: dict[str, str] = {}
    for pkg in ("pillow", "numpy", "torch", "torchvision", "onnx", "onnxruntime", "scikit-learn"):
        try:
            packages[pkg] = importlib.metadata.version(pkg)
        except importlib.metadata.PackageNotFoundError:
            packages[pkg] = "NOT_INSTALLED"
    return {
        "python_version": sys.version.split()[0],
        "platform": platform.platform(),
        "seed": seed,
        "packages": packages,
        "bit_exact_cross_platform": False,
        "reproducibility_note": "Deterministic within identical CPU runtime and package versions.",
    }


def _extract_rgb_mean_feature(raw_bytes: bytes) -> list[float]:
    import io

    from PIL import Image

    with Image.open(io.BytesIO(raw_bytes)) as img:
        rgb = img.convert("RGB").resize((16, 16))
        raw_pixels = list(rgb.get_flattened_data())
    pixels: list[tuple[int, int, int]] = [
        (int(p[0]), int(p[1]), int(p[2]))  # type: ignore[index]
        for p in raw_pixels
    ]
    n = float(len(pixels))
    if n <= 0:
        raise ValueError("Empty image pixel buffer.")
    r_mean = sum(p[0] for p in pixels) / (n * 255.0)
    g_mean = sum(p[1] for p in pixels) / (n * 255.0)
    b_mean = sum(p[2] for p in pixels) / (n * 255.0)
    feats = [round(r_mean, 6), round(g_mean, 6), round(b_mean, 6)]
    if not all(math.isfinite(v) for v in feats):
        raise ValueError("Non-finite feature value extracted from image.")
    return feats


def _softmax(scores: list[float]) -> list[float]:
    m = max(scores)
    exps = [math.exp(s - m) for s in scores]
    total = sum(exps)
    if not math.isfinite(total) or total <= 0:
        raise ValueError("Non-finite softmax denominator.")
    return [e / total for e in exps]


def run_bounded_synthetic_training_smoke(
    manifest: DatasetManifest,
    root_dir: Path,
    config: TrainingConfig,
    *,
    experiment_id: str,
) -> SyntheticTrainingResult:
    """Run deterministic pure-Python CPU centroid smoke training on synthetic fixtures ONLY.

    Writes NO production weights and never activates any inference model.
    """
    if not experiment_id.strip():
        raise ValueError("experiment_id must be non-empty.")
    validate_training_config(config)
    validate_dataset_manifest(manifest, root_dir, allow_real_data=False)
    validate_partition_integrity(manifest.records, require_group_metadata=True)

    train_recs = [r for r in manifest.records if r.partition == "train"]
    val_recs = [r for r in manifest.records if r.partition == "val"]
    test_recs = [r for r in manifest.records if r.partition == "independent_test"]
    if not train_recs or not val_recs:
        raise ValueError("Synthetic training requires non-empty train and val partitions.")

    rng = random.Random(config.seed)  # noqa: S311
    train_order = list(train_recs)
    rng.shuffle(train_order)

    labels = tuple(sorted({r.proposed_disease_label for r in train_recs}))
    if len(labels) < 2:
        raise ValueError("Synthetic training requires at least 2 distinct classes in train split.")

    train_feats: list[tuple[str, list[float]]] = []
    for rec in train_order:
        raw = (root_dir / rec.relative_path).read_bytes()
        train_feats.append((rec.proposed_disease_label, _extract_rgb_mean_feature(raw)))

    # Deterministic bounded centroid refinement (pure stdlib, CPU-only, non-finite guarded)
    centroids: dict[str, list[float]] = {lbl: [0.0, 0.0, 0.0] for lbl in labels}
    counts: dict[str, int] = dict.fromkeys(labels, 0)
    for lbl, feat in train_feats:
        for i in range(3):
            centroids[lbl][i] += feat[i]
        counts[lbl] += 1
    for lbl in labels:
        centroids[lbl] = [c / max(1, counts[lbl]) for c in centroids[lbl]]

    loss_history: list[float] = []
    for _epoch in range(min(config.epochs, 5)):
        epoch_loss = 0.0
        for lbl, feat in train_feats:
            scores = [
                -sum((feat[i] - centroids[c][i]) ** 2 for i in range(3)) * 8.0 for c in labels
            ]
            probs = _softmax(scores)
            target_idx = labels.index(lbl)
            p_true = max(1e-9, probs[target_idx])
            loss_val = -math.log(p_true)
            if not math.isfinite(loss_val):
                raise ValueError("Non-finite synthetic training loss detected.")
            epoch_loss += loss_val
        loss_history.append(round(epoch_loss / len(train_feats), 6))

    val_true: list[str] = []
    val_pred: list[str] = []
    val_probs: list[list[float]] = []
    for rec in val_recs:
        raw = (root_dir / rec.relative_path).read_bytes()
        feat = _extract_rgb_mean_feature(raw)
        scores = [-sum((feat[i] - centroids[c][i]) ** 2 for i in range(3)) * 8.0 for c in labels]
        probs = _softmax(scores)
        top_idx = max(range(len(probs)), key=lambda i: probs[i])
        val_true.append(rec.proposed_disease_label)
        val_pred.append(labels[top_idx])
        val_probs.append([round(p, 6) for p in probs])

    manifest_digest = hashlib.sha256(
        json.dumps(
            sorted((r.record_id, r.content_sha256, r.partition) for r in manifest.records),
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()

    lineage: dict[str, Any] = {
        "experiment_id": experiment_id,
        "dataset_id": manifest.dataset_id,
        "dataset_version": manifest.dataset_version,
        "dataset_manifest_sha256": manifest_digest,
        "taxonomy_version": manifest.taxonomy_version,
        "config_sha256": hashlib.sha256(
            json.dumps(
                {
                    "crop": config.crop,
                    "architecture": config.architecture,
                    "epochs": config.epochs,
                    "batch_size": config.batch_size,
                    "learning_rate": config.learning_rate,
                    "seed": config.seed,
                    "device": config.device,
                },
                sort_keys=True,
            ).encode("utf-8")
        ).hexdigest(),
        "synthetic_only": True,
        "production_promotion_eligible": False,
    }
    return SyntheticTrainingResult(
        experiment_id=experiment_id,
        crop=config.crop,
        architecture=config.architecture,
        labels=labels,
        seed=config.seed,
        epochs_executed=min(config.epochs, 5),
        train_count=len(train_recs),
        val_count=len(val_recs),
        test_count=len(test_recs),
        centroids={k: [round(v, 6) for v in vals] for k, vals in centroids.items()},
        train_loss_history=loss_history,
        val_predictions=val_pred,
        val_true=val_true,
        val_probabilities=val_probs,
        lineage=lineage,
        environment=capture_training_environment(seed=config.seed),
    )


def run_torch_onnx_synthetic_smoke(work_dir: Path, *, seed: int = 42) -> dict[str, Any]:
    """Run a tiny CPU-only PyTorch -> ONNX -> ONNX Runtime parity smoke test when installed.

    Executes NO network downloads, loads NO pretrained weights, and produces NO production model.
    """
    try:
        import numpy as np  # type: ignore[import-not-found]
        import onnxruntime as ort  # type: ignore[import-not-found]
        import torch  # type: ignore[import-not-found]
        from torch import nn  # type: ignore[import-not-found]
    except ImportError as exc:
        raise TrainingDependencyError(
            "Optional PyTorch/ONNX dependencies are not installed in this environment."
        ) from exc

    torch.manual_seed(seed)
    np.random.seed(seed)
    model = nn.Sequential(nn.Linear(3, 8), nn.ReLU(), nn.Linear(8, 2))
    x = torch.tensor(
        [[0.2, 0.8, 0.2], [0.25, 0.75, 0.2], [0.8, 0.25, 0.2], [0.85, 0.2, 0.25]],
        dtype=torch.float32,
    )
    y = torch.tensor([0, 0, 1, 1], dtype=torch.long)
    opt = torch.optim.Adam(model.parameters(), lr=0.05)
    loss_fn = nn.CrossEntropyLoss()
    for _ in range(2):
        opt.zero_grad()
        loss = loss_fn(model(x), y)
        if not bool(torch.isfinite(loss)):
            raise ValueError("Non-finite PyTorch synthetic smoke loss.")
        loss.backward()
        opt.step()

    model.eval()
    work_dir.mkdir(parents=True, exist_ok=True)
    onnx_path = work_dir / "synthetic_smoke_only.onnx"
    with torch.no_grad():
        torch_out = model(x).numpy()
        torch.onnx.export(
            model,
            (x,),
            str(onnx_path),
            input_names=["features"],
            output_names=["logits"],
            opset_version=17,
            dynamo=False,
        )

    sess = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
    ort_out = sess.run(None, {"features": x.numpy()})[0]
    max_abs_diff = float(np.max(np.abs(torch_out - ort_out)))
    if not math.isfinite(max_abs_diff) or max_abs_diff >= 1e-4:
        raise ValueError(f"ONNX Runtime parity drift exceeded tolerance: {max_abs_diff}")

    digest = hashlib.sha256(onnx_path.read_bytes()).hexdigest().lower()
    return {
        "onnx_path": str(onnx_path),
        "onnx_sha256": digest,
        "artifact_size_bytes": onnx_path.stat().st_size,
        "max_abs_diff": round(max_abs_diff, 8),
        "torch_version": torch.__version__,
        "onnxruntime_version": ort.__version__,
        "synthetic_only": True,
        "scientific_validity": "NOT_VERIFIED",
        "production_promotion_eligible": False,
    }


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
