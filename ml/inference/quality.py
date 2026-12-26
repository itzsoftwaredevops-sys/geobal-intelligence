"""Deterministic Pillow-based image quality assessment (resolution, brightness, blur)."""

from __future__ import annotations

import io
import warnings
from dataclasses import dataclass

from PIL import Image, UnidentifiedImageError

Image.MAX_IMAGE_PIXELS = 25_000_000
MAX_DIM_PX = 8192

MIN_RECOMMENDED_DIM_PX = 160
MIN_BRIGHTNESS = 35.0
MAX_BRIGHTNESS = 225.0
MIN_LAPLACIAN_VARIANCE = 45.0

_ALLOWED_FORMATS = frozenset({"JPEG", "PNG", "WEBP"})


def detect_allowed_image_format(raw: bytes) -> str | None:
    """Inspect magic bytes strictly allowing JPEG, PNG, and WebP only."""
    if len(raw) >= 3 and raw[:3] == b"\xff\xd8\xff":
        return "JPEG"
    if len(raw) >= 8 and raw[:8] == b"\x89PNG\r\n\x1a\n":
        return "PNG"
    if len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "WEBP"
    return None


@dataclass(frozen=True)
class ImageQualityResult:
    quality_score: float
    quality_status: str  # "PASSED" or "POOR_QUALITY_RECAPTURE"
    blur_variance: float
    mean_brightness: float
    issues: list[str]


def _laplacian_variance(gray_img: Image.Image) -> float:
    """Compute discrete 2D Laplacian variance on a downscaled grayscale image."""
    sample = gray_img.resize((128, 128), Image.Resampling.BILINEAR)
    pixels = sample.load()
    if pixels is None:
        return 0.0
    width, height = sample.size
    values: list[float] = []
    for y in range(1, height - 1):
        for x in range(1, width - 1):
            center = float(pixels[x, y])  # type: ignore[arg-type]
            lap = (
                -4.0 * center
                + float(pixels[x - 1, y])  # type: ignore[arg-type]
                + float(pixels[x + 1, y])  # type: ignore[arg-type]
                + float(pixels[x, y - 1])  # type: ignore[arg-type]
                + float(pixels[x, y + 1])  # type: ignore[arg-type]
            )
            values.append(lap)
    if not values:
        return 0.0
    mean = sum(values) / len(values)
    return sum((v - mean) ** 2 for v in values) / len(values)


def assess_image_quality(image_bytes: bytes) -> ImageQualityResult:
    """Score uploaded crop image clarity without ML weights; guides recapture on poor inputs."""
    detected_format = detect_allowed_image_format(image_bytes)
    if detected_format is None:
        return ImageQualityResult(
            quality_score=0.0,
            quality_status="POOR_QUALITY_RECAPTURE",
            blur_variance=0.0,
            mean_brightness=0.0,
            issues=["UNSUPPORTED_IMAGE_FORMAT"],
        )

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(image_bytes)) as img:
                decoded_format = (img.format or "").upper()
                if decoded_format not in _ALLOWED_FORMATS or decoded_format != detected_format:
                    return ImageQualityResult(
                        quality_score=0.0,
                        quality_status="POOR_QUALITY_RECAPTURE",
                        blur_variance=0.0,
                        mean_brightness=0.0,
                        issues=["UNSUPPORTED_IMAGE_FORMAT"],
                    )
                width, height = img.size
                if width > MAX_DIM_PX or height > MAX_DIM_PX or width * height > 25_000_000:
                    return ImageQualityResult(
                        quality_score=0.0,
                        quality_status="POOR_QUALITY_RECAPTURE",
                        blur_variance=0.0,
                        mean_brightness=0.0,
                        issues=["IMAGE_TOO_LARGE"],
                    )
                gray = img.convert("L")
                hist = gray.histogram()
                total_pixels = sum(hist)
                mean_brightness = (
                    sum(level * count for level, count in enumerate(hist)) / total_pixels
                    if total_pixels > 0
                    else 0.0
                )
                blur_var = _laplacian_variance(gray)
    except (
        UnidentifiedImageError,
        OSError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ):
        return ImageQualityResult(
            quality_score=0.0,
            quality_status="POOR_QUALITY_RECAPTURE",
            blur_variance=0.0,
            mean_brightness=0.0,
            issues=["UNREADABLE_IMAGE"],
        )

    issues: list[str] = []
    score = 1.0

    if width < MIN_RECOMMENDED_DIM_PX or height < MIN_RECOMMENDED_DIM_PX:
        issues.append("LOW_RESOLUTION")
        score -= 0.30
    if mean_brightness < MIN_BRIGHTNESS:
        issues.append("TOO_DARK")
        score -= 0.35
    elif mean_brightness > MAX_BRIGHTNESS:
        issues.append("OVEREXPOSED_GLARE")
        score -= 0.30
    if blur_var < MIN_LAPLACIAN_VARIANCE:
        issues.append("BLURRY_MOTION_OR_FOCUS")
        score -= 0.40

    clamped_score = round(max(0.0, min(1.0, score)), 3)
    status = "PASSED" if not issues and clamped_score >= 0.65 else "POOR_QUALITY_RECAPTURE"
    return ImageQualityResult(
        quality_score=clamped_score,
        quality_status=status,
        blur_variance=round(blur_var, 2),
        mean_brightness=round(mean_brightness, 2),
        issues=issues,
    )
