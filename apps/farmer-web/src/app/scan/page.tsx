"use client";

import React, { useState } from "react";
import { Camera, CheckCircle2, Cpu } from "lucide-react";
import { useTranslation } from "@geobal/localization";
import type { CropCode, CropVisionStatus, LocalImageDraftRecord } from "@geobal/shared-types";
import {
  AiStatusBanner,
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Select
} from "@geobal/ui";
import { FarmerShell } from "@/components/FarmerShell";
import { useOffline } from "@/components/OfflineProvider";
import {
  compressImageForLowBandwidth,
  validateImageFileForCapture
} from "@/lib/offline/imageCompression";

export default function FarmerScanPage() {
  const { t } = useTranslation();
  const { onnxGate, queueObservationCapture, imageDrafts, storageBackend } = useOffline();
  const [selectedCrop, setSelectedCrop] = useState<CropCode>("maize");
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [fileName, setFileName] = useState<string | null>(null);
  const [compressionNote, setCompressionNote] = useState<string | null>(null);
  const [captureError, setCaptureError] = useState<string | null>(null);
  const [statusPreview, setStatusPreview] = useState<CropVisionStatus>("NOT_TRAINED");
  const [reviewRequested, setReviewRequested] = useState(false);

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setCaptureError(null);
    setCompressionNote(null);

    const validation = validateImageFileForCapture(file);
    if (!validation.valid) {
      setCaptureError(validation.reason ?? "Invalid image file.");
      return;
    }

    const compressed = await compressImageForLowBandwidth(file, { maxEdgePx: 1280, quality: 0.78 });
    setFileName(file.name);
    setPreviewUrl(compressed.dataUrl);

    const draft: LocalImageDraftRecord = {
      id: `img-${Date.now().toString(36)}`,
      fileName: file.name,
      mimeType: compressed.mimeType,
      originalBytes: compressed.originalBytes,
      compressedBytes: compressed.compressedBytes,
      widthPx: compressed.widthPx,
      heightPx: compressed.heightPx,
      cropCode: selectedCrop,
      dataUrl: compressed.dataUrl,
      capturedAt: new Date().toISOString(),
      exifStrippedClientSide: compressed.exifStrippedClientSide
    };
    await queueObservationCapture(draft);

    const origKb = Math.max(1, Math.round(compressed.originalBytes / 1024));
    const compKb = Math.max(1, Math.round(compressed.compressedBytes / 1024));
    setCompressionNote(
      `Saved locally (${storageBackend}) & queued for sync: ${origKb} KB → ${compKb} KB` +
        (compressed.exifStrippedClientSide ? " (EXIF stripped client-side)." : ".")
    );
  };

  return (
    <FarmerShell pageTitle={t.nav.scan} showSimulatedBanner={false}>
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12 lg:items-start lg:gap-6">
        <Card className="lg:col-span-7">
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <CardTitle>CropVision Scanner</CardTitle>
              <Badge variant="neutral">NOT_TRAINED</Badge>
            </div>
            <CardDescription>
              Your photo stays on this device until it syncs. Automated disease screening is
              currently turned off (<strong>NOT_TRAINED</strong>), and photos are resized locally to
              save mobile data.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <Select
              label="Crop"
              value={selectedCrop}
              onChange={(e) => setSelectedCrop(e.target.value as CropCode)}
              options={[
                { value: "maize", label: t.crops.maize },
                { value: "rice", label: t.crops.rice },
                { value: "sorghum", label: t.crops.sorghum }
              ]}
            />

            <label
              htmlFor="crop-photo-input"
              className="flex min-h-[140px] cursor-pointer flex-col items-center justify-center gap-2 rounded-card border-2 border-dashed border-border-subtle bg-subtle p-5 text-center hover:border-brand-primary"
            >
              <Camera className="h-8 w-8 text-brand-primary" aria-hidden="true" />
              <span className="text-sm font-medium text-ink-primary">
                {fileName ? `Selected: ${fileName}` : "Tap to take or select crop photo"}
              </span>
              <span className="text-xs text-ink-secondary">
                JPEG, PNG, or WebP (max 10 MB; compressed locally for low bandwidth)
              </span>
              <input
                id="crop-photo-input"
                type="file"
                accept="image/jpeg,image/png,image/webp"
                capture="environment"
                onChange={(e) => void handleFileChange(e)}
                className="sr-only"
              />
            </label>

            {captureError && (
              <p role="alert" className="text-xs font-medium text-status-danger">
                {captureError}
              </p>
            )}

            {compressionNote && (
              <p role="status" className="text-xs font-medium text-status-healthy">
                {compressionNote}
              </p>
            )}

            {previewUrl && (
              <img
                src={previewUrl}
                alt="Selected crop leaf preview"
                className="max-h-64 w-full rounded-card border border-border-subtle object-cover"
              />
            )}

            {imageDrafts.length > 0 && (
              <p className="text-xs text-ink-secondary tabular-nums">
                Local drafts saved on device: {imageDrafts.length} photo(s).
              </p>
            )}
          </CardContent>
        </Card>

        <div className="flex flex-col gap-4 lg:col-span-5">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Capture tips</CardTitle>
              <CardDescription>
                Clear photos help a qualified agronomist review your observation.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <ul className="flex flex-col gap-2.5 text-sm text-ink-secondary">
                <li className="flex items-start gap-2.5">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-status-healthy" aria-hidden="true" />
                  <span>Use steady daylight without harsh glare or shadows.</span>
                </li>
                <li className="flex items-start gap-2.5">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-status-healthy" aria-hidden="true" />
                  <span>Center the affected leaf and fill most of the frame.</span>
                </li>
                <li className="flex items-start gap-2.5">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-status-healthy" aria-hidden="true" />
                  <span>Include a second photo of a healthy plant for comparison.</span>
                </li>
              </ul>
            </CardContent>
          </Card>

          <details className="group rounded-card border border-border-subtle bg-surface">
          <summary className="flex min-h-[46px] cursor-pointer list-none items-center justify-between gap-2 px-4 py-3 text-sm font-semibold text-ink-primary hover:bg-subtle">
            <span>Technical diagnostics &amp; inference status</span>
            <Badge variant="neutral">{onnxGate.status}</Badge>
          </summary>
          <div className="flex flex-col gap-4 border-t border-border-subtle p-4">
            <Card>
              <CardHeader>
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Cpu className="h-5 w-5 text-brand-primary" aria-hidden="true" />
                    <CardTitle className="text-base">On-Device ONNX Gate</CardTitle>
                  </div>
                  <Badge variant="neutral">{onnxGate.status}</Badge>
                </div>
                <CardDescription>{onnxGate.reason}</CardDescription>
              </CardHeader>
              <CardContent className="text-xs text-ink-secondary tabular-nums">
                Browser compute: {onnxGate.webAssemblySupported ? "Supported" : "Unavailable"} ·
                Budget: {Math.round(onnxGate.maxAllowedBytes / (1024 * 1024))} MB max · Enabled:{" "}
                {onnxGate.enabled ? "Yes" : "No"}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-base">Inference Status Preview</CardTitle>
                <CardDescription>
                  Baseline status is <strong>NOT_TRAINED</strong>. Preview alternate honest states:
                </CardDescription>
              </CardHeader>
              <CardContent className="flex flex-col gap-3">
                <div className="flex flex-wrap gap-2" role="group" aria-label="CropVision status states">
                  {(
                    [
                      "NOT_TRAINED",
                      "MODEL_UNAVAILABLE",
                      "UNCERTAIN_HUMAN_REVIEW_REQUIRED"
                    ] as CropVisionStatus[]
                  ).map((st) => (
                    <Button
                      key={st}
                      size="sm"
                      variant={statusPreview === st ? "primary" : "outline"}
                      aria-pressed={statusPreview === st}
                      onClick={() => setStatusPreview(st)}
                    >
                      {st}
                    </Button>
                  ))}
                </div>

                <div aria-live="polite">
                  <AiStatusBanner
                    status={statusPreview}
                    onRequestReview={() => setReviewRequested(true)}
                  />
                </div>

                <p className="text-xs text-ink-secondary">
                  If the analysis service is busy or unreachable, the app never invents a disease
                  diagnosis or treatment recommendation.
                </p>

                {reviewRequested && (
                  <p role="status" className="text-xs font-medium text-status-healthy">
                    Agronomist escalation request queued locally. Qualified review is required
                    before action.
                  </p>
                )}
              </CardContent>
            </Card>
          </div>
        </details>
        </div>
      </div>
    </FarmerShell>
  );
}
