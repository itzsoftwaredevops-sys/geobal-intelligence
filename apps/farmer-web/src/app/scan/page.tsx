"use client";

import React, { useState } from "react";
import { Camera, CheckCircle2 } from "lucide-react";
import { useTranslation } from "@geobal/localization";
import type { CropVisionStatus } from "@geobal/shared-types";
import {
  AiStatusBanner,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Select
} from "@geobal/ui";
import { FarmerShell } from "@/components/FarmerShell";

export default function FarmerScanPage() {
  const { t } = useTranslation();
  const [selectedCrop, setSelectedCrop] = useState("maize");
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [fileName, setFileName] = useState<string | null>(null);
  const [statusPreview, setStatusPreview] = useState<CropVisionStatus>("NOT_TRAINED");
  const [reviewRequested, setReviewRequested] = useState(false);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setFileName(file.name);
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
  };

  return (
    <FarmerShell pageTitle={t.nav.scan} showSimulatedBanner={false}>
      <div className="flex flex-col gap-4">
        <Card>
          <CardHeader>
            <CardTitle>CropVision Scanner</CardTitle>
            <CardDescription>
              Capture clear leaf or plant photographs. Client-side compression and server-side magic-byte/EXIF checks connect in Phases 4–5.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <Select
              label="Crop"
              value={selectedCrop}
              onChange={(e) => setSelectedCrop(e.target.value)}
              options={[
                { value: "maize", label: t.crops.maize },
                { value: "rice", label: t.crops.rice },
                { value: "sorghum", label: t.crops.sorghum }
              ]}
            />

            <label
              htmlFor="crop-photo-input"
              className="flex min-h-[120px] cursor-pointer flex-col items-center justify-center gap-2 rounded-card border-2 border-dashed border-border-subtle bg-subtle p-4 text-center hover:border-brand-primary"
            >
              <Camera className="h-8 w-8 text-brand-primary" aria-hidden="true" />
              <span className="text-sm font-medium text-ink-primary">
                {fileName ? `Selected: ${fileName}` : "Tap to take or select crop photo"}
              </span>
              <span className="text-xs text-ink-secondary">JPEG, PNG, or WebP (local preview only)</span>
              <input
                id="crop-photo-input"
                type="file"
                accept="image/jpeg,image/png,image/webp"
                capture="environment"
                onChange={handleFileChange}
                className="sr-only"
              />
            </label>

            {previewUrl && (
              <img
                src={previewUrl}
                alt="Selected crop leaf preview"
                className="max-h-64 w-full rounded-card border border-border-subtle object-cover"
              />
            )}

            <ul className="flex flex-col gap-1.5 text-xs text-ink-secondary">
              <li className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-status-healthy" aria-hidden="true" />
                Use steady daylight without harsh glare or shadows.
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-status-healthy" aria-hidden="true" />
                Center the affected leaf and fill most of the frame.
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-status-healthy" aria-hidden="true" />
                Include a second photo of a healthy plant for comparison.
              </li>
            </ul>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Inference Status Contract</CardTitle>
            <CardDescription>
              Actual Phase 1 default is <strong>NOT_TRAINED</strong>. Preview alternate honest API states below:
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-3">
            <div className="flex flex-wrap gap-2">
              {(["NOT_TRAINED", "MODEL_UNAVAILABLE", "UNCERTAIN_HUMAN_REVIEW_REQUIRED"] as CropVisionStatus[]).map(
                (st) => (
                  <Button
                    key={st}
                    size="sm"
                    variant={statusPreview === st ? "primary" : "outline"}
                    onClick={() => setStatusPreview(st)}
                  >
                    {st}
                  </Button>
                )
              )}
            </div>

            <AiStatusBanner
              status={statusPreview}
              onRequestReview={() => setReviewRequested(true)}
            />

            {reviewRequested && (
              <p role="status" className="text-xs font-medium text-status-healthy">
                Agronomist escalation queue UI verified. Real submission connects in Phase 6.
              </p>
            )}
          </CardContent>
        </Card>
      </div>
    </FarmerShell>
  );
}
