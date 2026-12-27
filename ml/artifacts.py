"""Model artifact manifest integrity, safe loading & synthetic CPU benchmarks (Phase 26G/26H).

Security invariants:
- NO unsafe object deserialization (strictly rejects legacy Python serialization formats).
- NO remote downloads, NO path traversal, NO symlink escapes outside trusted_root.
- SHA-256 digest checks verify integrity against a trusted reference ONLY; they do NOT
  establish independent publisher authenticity or cryptographic signing trust.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import platform
import re
import sys
import time
import tracemalloc
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ml.inference.quality import assess_image_quality

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_URL_PREFIXES = ("http://", "https://", "ftp://", "file://", "s3://", "gs://", "az://")
ALLOWED_ARTIFACT_FORMATS = frozenset({"onnx", "synthetic_linear_json"})
FORBIDDEN_EXTENSIONS = frozenset({".pkl", ".pck", ".pt", ".pth", ".joblib", ".dill", ".bin"})
DEFAULT_MAX_MANIFEST_BYTES = 65_536
DEFAULT_MAX_ARTIFACT_BYTES = 50 * 1024 * 1024


@dataclass(frozen=True)
class ModelArtifactManifest:
    artifact_id: str
    architecture_id: str
    model_version: str
    artifact_format: str
    artifact_relative_path: str
    artifact_size_bytes: int
    artifact_sha256: str
    trusted_manifest_ref: str
    dataset_version: str
    dataset_provenance_status: str
    taxonomy_version: str
    training_config_id: str
    training_run_id: str
    evaluation_run_id: str
    evaluation_evidence_class: str
    runtime_compatibility: str
    is_synthetic: bool
    promotion_status: str
    review_status: str
    hmac_signature_hex: str | None = None
    authenticity_note: str = "SHA256_INTEGRITY_ONLY_NOT_PUBLISHER_AUTHENTICITY"


def _compute_file_sha256_bounded(path: Path, max_bytes: int) -> tuple[str, int]:
    h = hashlib.sha256()
    total = 0
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65_536)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise ValueError(f"Artifact exceeds maximum allowed size ({max_bytes} bytes).")
            h.update(chunk)
    return h.hexdigest().lower(), total


def _resolve_trusted_path(trusted_root: Path, relative_path: str) -> Path:
    if not relative_path or not relative_path.strip():
        raise ValueError("Empty artifact path rejected.")
    low = relative_path.strip().lower()
    if any(low.startswith(p) for p in _URL_PREFIXES):
        raise ValueError(f"Remote artifact URL rejected: {relative_path!r}")
    if "\\" in relative_path:
        raise ValueError(f"Backslash path rejected: {relative_path!r}")
    rel = Path(relative_path)
    if rel.is_absolute() or ".." in rel.parts:
        raise ValueError(f"Unsafe artifact path traversal rejected: {relative_path!r}")
    root_resolved = trusted_root.resolve()
    candidate = root_resolved / rel
    if candidate.is_symlink():
        target = candidate.resolve()
        try:
            target.relative_to(root_resolved)
        except ValueError as exc:
            raise ValueError(f"Artifact symlink escapes trusted root: {relative_path!r}") from exc
    resolved = candidate.resolve()
    try:
        resolved.relative_to(root_resolved)
    except ValueError as exc:
        raise ValueError(f"Artifact path escapes trusted root: {relative_path!r}") from exc
    return resolved


def parse_manifest_file(
    manifest_path: Path, *, max_manifest_bytes: int = DEFAULT_MAX_MANIFEST_BYTES
) -> ModelArtifactManifest:
    if not manifest_path.is_file():
        raise ValueError("Model manifest file not found.")
    size = manifest_path.stat().st_size
    if size <= 0 or size > max_manifest_bytes:
        raise ValueError(
            f"Model manifest size ({size} bytes) outside allowed bound [1, {max_manifest_bytes}]."
        )
    raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Model manifest must be a JSON object.")
    required = (
        "artifact_id",
        "architecture_id",
        "model_version",
        "artifact_format",
        "artifact_relative_path",
        "artifact_size_bytes",
        "artifact_sha256",
        "trusted_manifest_ref",
        "dataset_version",
        "dataset_provenance_status",
        "taxonomy_version",
        "training_config_id",
        "training_run_id",
        "evaluation_run_id",
        "evaluation_evidence_class",
        "runtime_compatibility",
        "is_synthetic",
        "promotion_status",
        "review_status",
    )
    missing = [k for k in required if k not in raw]
    if missing:
        raise ValueError(f"Model manifest missing required fields: {missing}")
    return ModelArtifactManifest(
        artifact_id=str(raw["artifact_id"]),
        architecture_id=str(raw["architecture_id"]),
        model_version=str(raw["model_version"]),
        artifact_format=str(raw["artifact_format"]),
        artifact_relative_path=str(raw["artifact_relative_path"]),
        artifact_size_bytes=int(raw["artifact_size_bytes"]),
        artifact_sha256=str(raw["artifact_sha256"]),
        trusted_manifest_ref=str(raw["trusted_manifest_ref"]),
        dataset_version=str(raw["dataset_version"]),
        dataset_provenance_status=str(raw["dataset_provenance_status"]),
        taxonomy_version=str(raw["taxonomy_version"]),
        training_config_id=str(raw["training_config_id"]),
        training_run_id=str(raw["training_run_id"]),
        evaluation_run_id=str(raw["evaluation_run_id"]),
        evaluation_evidence_class=str(raw["evaluation_evidence_class"]),
        runtime_compatibility=str(raw["runtime_compatibility"]),
        is_synthetic=bool(raw["is_synthetic"]),
        promotion_status=str(raw["promotion_status"]),
        review_status=str(raw["review_status"]),
        hmac_signature_hex=(
            str(raw["hmac_signature_hex"]) if raw.get("hmac_signature_hex") is not None else None
        ),
    )


def compute_manifest_hmac(manifest_bytes: bytes, key: bytes) -> str:
    return hmac.new(key, manifest_bytes, hashlib.sha256).hexdigest().lower()


def validate_and_verify_artifact(
    manifest_path: Path,
    expected_sha256: str,
    *,
    trusted_root: Path,
    expected_architecture: str,
    expected_taxonomy_version: str,
    max_manifest_bytes: int = DEFAULT_MAX_MANIFEST_BYTES,
    max_artifact_bytes: int = DEFAULT_MAX_ARTIFACT_BYTES,
    allow_synthetic_for_test: bool = False,
    hmac_key: bytes | None = None,
) -> ModelArtifactManifest:
    """Strictly verify model manifest, bounds, format, digest, compatibility & policy."""
    norm_expected = expected_sha256.strip().lower()
    if not _SHA256_RE.match(norm_expected):
        raise ValueError("Trusted expected SHA-256 reference is invalid.")

    manifest = parse_manifest_file(manifest_path, max_manifest_bytes=max_manifest_bytes)

    if manifest.is_synthetic and not allow_synthetic_for_test:
        raise ValueError(
            "Synthetic artifacts cannot be loaded as operational/production models (ART-10)."
        )

    fmt = manifest.artifact_format.strip().lower()
    if fmt not in ALLOWED_ARTIFACT_FORMATS:
        raise ValueError(f"Unsupported or unsafe artifact format rejected: {fmt!r}")

    suffix = Path(manifest.artifact_relative_path).suffix.lower()
    if suffix in FORBIDDEN_EXTENSIONS:
        raise ValueError(
            f"Unsafe deserialization file extension rejected: {suffix!r} (ART-09)."
        )

    if manifest.architecture_id != expected_architecture:
        raise ValueError(
            f"Architecture incompatibility: expected={expected_architecture!r}, "
            f"actual={manifest.architecture_id!r}."
        )
    if manifest.taxonomy_version != expected_taxonomy_version:
        raise ValueError(
            f"Taxonomy incompatibility: expected={expected_taxonomy_version!r}, "
            f"actual={manifest.taxonomy_version!r}."
        )

    if manifest.artifact_size_bytes <= 0 or manifest.artifact_size_bytes > max_artifact_bytes:
        raise ValueError(
            f"Declared artifact size ({manifest.artifact_size_bytes} bytes) exceeds allowed bound."
        )

    manifest_sha = manifest.artifact_sha256.strip().lower()
    if not _SHA256_RE.match(manifest_sha):
        raise ValueError("Manifest artifact_sha256 is invalid.")
    if not hmac.compare_digest(manifest_sha, norm_expected):
        raise ValueError("Manifest SHA-256 does not match trusted expected reference.")

    artifact_path = _resolve_trusted_path(trusted_root, manifest.artifact_relative_path)
    if not artifact_path.is_file():
        raise ValueError("Model artifact file not found.")

    actual_sha, actual_size = _compute_file_sha256_bounded(artifact_path, max_artifact_bytes)
    if actual_size != manifest.artifact_size_bytes:
        raise ValueError(
            f"Artifact byte size mismatch: manifest={manifest.artifact_size_bytes}, "
            f"actual={actual_size}."
        )
    if not hmac.compare_digest(actual_sha, norm_expected):
        raise ValueError("Artifact SHA-256 integrity verification failed (modified artifact).")

    if hmac_key is not None:
        if not manifest.hmac_signature_hex or not _SHA256_RE.match(
            manifest.hmac_signature_hex.strip().lower()
        ):
            raise ValueError("Missing or malformed artifact HMAC signature.")
        expected_sig = compute_manifest_hmac(actual_sha.encode("ascii"), hmac_key)
        if not hmac.compare_digest(expected_sig, manifest.hmac_signature_hex.strip().lower()):
            raise ValueError("Artifact HMAC signature verification failed.")

    return manifest


def run_synthetic_cpu_benchmark(
    *, sample_count: int = 5, warmup_count: int = 1
) -> dict[str, Any]:
    """Run bounded synthetic CPU-only preprocessing & digest-verification benchmark (26H).

    Results reflect ONLY the current synthetic workload and MUST NOT be used for production
    capacity sizing, SLOs, SLAs, or latency claims.
    """
    import io

    from PIL import Image

    if sample_count < 1 or sample_count > 50 or warmup_count < 0 or warmup_count > 10:
        raise ValueError("Benchmark sample/warmup counts exceed safe bounds.")

    buf = io.BytesIO()
    Image.new("RGB", (128, 128), color=(60, 140, 70)).save(buf, format="PNG")
    img_bytes = buf.getvalue()

    for _ in range(warmup_count):
        _ = assess_image_quality(img_bytes)
        _ = hashlib.sha256(img_bytes).hexdigest()

    tracemalloc.start()
    latencies_ms: list[float] = []
    for _ in range(sample_count):
        t0 = time.perf_counter()
        _ = assess_image_quality(img_bytes)
        _ = hashlib.sha256(img_bytes).hexdigest()
        latencies_ms.append(round((time.perf_counter() - t0) * 1000.0, 3))
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    latencies_sorted = sorted(latencies_ms)
    return {
        "python_version": sys.version.split()[0],
        "platform": platform.platform(),
        "execution_mode": "cpu_in_process_synthetic",
        "sample_count": sample_count,
        "warmup_count": warmup_count,
        "input_bytes": len(img_bytes),
        "input_dimensions": "128x128_PNG",
        "batch_size": 1,
        "min_ms": latencies_sorted[0],
        "max_ms": latencies_sorted[-1],
        "mean_ms": round(sum(latencies_ms) / len(latencies_ms), 3),
        "peak_python_traced_kb": round(peak_bytes / 1024.0, 2),
        "methodology": "wall-clock perf_counter around assess_image_quality + sha256",
        "limitations": [
            "SYNTHETIC_CPU_ONLY_NOT_PRODUCTION_CAPACITY",
            "EXCLUDES_NEURAL_MODEL_FORWARD_PASS_AND_NETWORK_IO",
        ],
    }
