"use client";

import React from "react";
import { useTranslation } from "@geobal/localization";
import { Card, CardContent, CardHeader, CardTitle, ConfusionMatrixView } from "@geobal/ui";
import { ResearchShell } from "@/components/ResearchShell";

const REQUIRED_METRICS = [
  "Overall Accuracy",
  "Per-Class Precision & Recall",
  "Macro F1 Score",
  "Confusion Matrix",
  "Calibration (ECE / Brier)",
  "Unknown / OOD Rejection Rate",
  "External Field Validation",
  "CPU Latency (ms) & ONNX Size (MB)"
];

export default function ResearchEvaluationPage() {
  const { t } = useTranslation();

  return (
    <ResearchShell pageTitle={t.nav.evaluation}>
      <div className="flex flex-col gap-6">
        <Card className="border-t-2 border-t-[#285F64]">
          <CardHeader>
            <CardTitle>Mandatory Evaluation Protocol (Missing Evidence Prerequisites)</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <p className="text-sm text-ink-secondary">
              CropVision remains <code className="font-mono text-xs font-semibold">NOT_TRAINED</code>.
              Real evaluation metrics remain empty until licensed datasets are cleared, grouped splits
              are frozen, authorized compute training completes, and independent external field
              validation is signed off by qualified agronomists.
            </p>
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
              {REQUIRED_METRICS.map((metric) => (
                <div
                  key={metric}
                  className="rounded-input border border-border-subtle bg-canvas px-3 py-2.5 text-sm font-medium text-ink-primary"
                >
                  {metric}
                </div>
              ))}
            </div>
          </CardContent>
        </Card>

        <ConfusionMatrixView data={null} />
      </div>
    </ResearchShell>
  );
}
