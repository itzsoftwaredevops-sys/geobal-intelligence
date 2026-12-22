export const MAX_CAPTURE_BYTES = 10 * 1024 * 1024;
export const ALLOWED_CAPTURE_MIMES = ["image/jpeg", "image/png", "image/webp"] as const;

export interface CaptureValidationResult {
  valid: boolean;
  reason: string | null;
}

export interface CompressedCaptureResult {
  dataUrl: string;
  mimeType: string;
  originalBytes: number;
  compressedBytes: number;
  widthPx: number;
  heightPx: number;
  exifStrippedClientSide: boolean;
}

export function validateImageFileForCapture(file: {
  type: string;
  size: number;
}): CaptureValidationResult {
  const normalizedMime = file.type.trim().toLowerCase();
  const isAllowed = (ALLOWED_CAPTURE_MIMES as readonly string[]).includes(normalizedMime);
  if (!isAllowed) {
    return {
      valid: false,
      reason: "Unsupported image format. Please capture a JPEG, PNG, or WebP photograph."
    };
  }
  if (file.size <= 0) {
    return {
      valid: false,
      reason: "Selected image file is empty."
    };
  }
  if (file.size > MAX_CAPTURE_BYTES) {
    return {
      valid: false,
      reason: "Image exceeds the 10 MB safety limit. Please capture a smaller photo."
    };
  }
  return { valid: true, reason: null };
}

export function computeConstrainedDimensions(
  width: number,
  height: number,
  maxEdgePx = 1280
): { width: number; height: number } {
  const safeW = Math.max(1, Math.round(width));
  const safeH = Math.max(1, Math.round(height));
  const longest = Math.max(safeW, safeH);
  if (longest <= maxEdgePx) {
    return { width: safeW, height: safeH };
  }
  const scale = maxEdgePx / longest;
  return {
    width: Math.max(1, Math.round(safeW * scale)),
    height: Math.max(1, Math.round(safeH * scale))
  };
}

function estimateDataUrlBytes(dataUrl: string): number {
  const commaIdx = dataUrl.indexOf(",");
  if (commaIdx === -1) return 0;
  const base64Len = dataUrl.length - commaIdx - 1;
  return Math.max(0, Math.floor((base64Len * 3) / 4));
}

function readFileAsDataUrl(file: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === "string") {
        resolve(reader.result);
      } else {
        reject(new Error("Could not read file as data URL."));
      }
    };
    reader.onerror = () => reject(reader.error ?? new Error("FileReader failed."));
    reader.readAsDataURL(file);
  });
}

function loadImageElement(src: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error("Failed to decode image for compression."));
    img.src = src;
  });
}

export async function compressImageForLowBandwidth(
  file: File,
  options?: { maxEdgePx?: number; quality?: number }
): Promise<CompressedCaptureResult> {
  const maxEdgePx = options?.maxEdgePx ?? 1280;
  const quality = options?.quality ?? 0.78;
  const rawDataUrl = await readFileAsDataUrl(file);

  if (typeof document === "undefined") {
    return {
      dataUrl: rawDataUrl,
      mimeType: file.type || "image/jpeg",
      originalBytes: file.size,
      compressedBytes: file.size,
      widthPx: 0,
      heightPx: 0,
      exifStrippedClientSide: false
    };
  }

  try {
    const img = await loadImageElement(rawDataUrl);
    const dims = computeConstrainedDimensions(img.naturalWidth || img.width, img.naturalHeight || img.height, maxEdgePx);
    const canvas = document.createElement("canvas");
    canvas.width = dims.width;
    canvas.height = dims.height;
    const ctx = canvas.getContext("2d");
    if (!ctx) {
      throw new Error("Canvas 2D context unavailable.");
    }
    // Re-encoding through Canvas strips camera EXIF metadata client-side.
    ctx.drawImage(img, 0, 0, dims.width, dims.height);
    const compressedUrl = canvas.toDataURL("image/jpeg", quality);
    const compressedBytes = estimateDataUrlBytes(compressedUrl);
    return {
      dataUrl: compressedUrl,
      mimeType: "image/jpeg",
      originalBytes: file.size,
      compressedBytes: compressedBytes > 0 ? compressedBytes : file.size,
      widthPx: dims.width,
      heightPx: dims.height,
      exifStrippedClientSide: true
    };
  } catch {
    return {
      dataUrl: rawDataUrl,
      mimeType: file.type || "image/jpeg",
      originalBytes: file.size,
      compressedBytes: file.size,
      widthPx: 0,
      heightPx: 0,
      exifStrippedClientSide: false
    };
  }
}
