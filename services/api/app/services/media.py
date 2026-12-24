"""Secure image upload inspection, decompression-bomb protection, and EXIF stripping."""

from __future__ import annotations

import hashlib
import io
import warnings
from dataclasses import dataclass

from fastapi import HTTPException, status
from PIL import Image, UnidentifiedImageError

Image.MAX_IMAGE_PIXELS = 25_000_000

MIN_DIM_PX = 32
MAX_DIM_PX = 8192

_ALLOWED_SIGNATURES: dict[str, tuple[str, str]] = {
    "JPEG": ("image/jpeg", "jpg"),
    "PNG": ("image/png", "png"),
    "WEBP": ("image/webp", "webp"),
}


@dataclass(frozen=True)
class SanitizedImage:
    content: bytes
    mime_type: str
    extension: str
    width_px: int
    height_px: int
    size_bytes: int
    sha256_hash: str


def detect_image_magic_mime(raw: bytes) -> str | None:
    """Inspect magic bytes strictly allowing JPEG, PNG, and WebP only."""
    if len(raw) >= 3 and raw[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if len(raw) >= 8 and raw[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "image/webp"
    return None


def sanitize_uploaded_image(raw: bytes, *, max_bytes: int) -> SanitizedImage:
    """Validate magic bytes, pixel limits, decode safely, and re-encode with zero EXIF/GPS."""
    if not raw:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded image file is empty.",
        )
    if len(raw) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Image exceeds maximum allowed size ({max_bytes} bytes).",
        )

    detected_mime = detect_image_magic_mime(raw)
    if detected_mime is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported or invalid image format. Only JPEG, PNG, and WebP are allowed.",
        )

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw)) as img:
                img_format = (img.format or "").upper()
                if img_format not in _ALLOWED_SIGNATURES:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Decoded image format is not permitted.",
                    )
                width, height = img.size
                if (
                    width < MIN_DIM_PX
                    or height < MIN_DIM_PX
                    or width > MAX_DIM_PX
                    or height > MAX_DIM_PX
                ):
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=(
                            f"Image dimensions must be between {MIN_DIM_PX}px and {MAX_DIM_PX}px."
                        ),
                    )
                if width * height > 25_000_000:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Image pixel count exceeds safety limit.",
                    )

                img.load()
                mime_type, extension = _ALLOWED_SIGNATURES[img_format]
                if mime_type != detected_mime:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Image header does not match decoded content.",
                    )

                # Copy pure pixel buffer into a new Image to strip EXIF, GPS, XMP, and polyglots.
                target_mode = (
                    "RGBA" if (img_format == "PNG" and img.mode in {"RGBA", "LA"}) else "RGB"
                )
                converted = img.convert(target_mode)
                clean = Image.frombytes(target_mode, converted.size, converted.tobytes())

                out = io.BytesIO()
                if img_format == "JPEG":
                    clean.save(out, format="JPEG", quality=88, optimize=True)
                elif img_format == "PNG":
                    clean.save(out, format="PNG", optimize=True)
                else:
                    clean.save(out, format="WEBP", quality=85)

                sanitized_bytes = out.getvalue()
    except HTTPException:
        raise
    except (
        UnidentifiedImageError,
        OSError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image could not be safely decoded.",
        ) from exc

    return SanitizedImage(
        content=sanitized_bytes,
        mime_type=mime_type,
        extension=extension,
        width_px=width,
        height_px=height,
        size_bytes=len(sanitized_bytes),
        sha256_hash=hashlib.sha256(sanitized_bytes).hexdigest(),
    )
