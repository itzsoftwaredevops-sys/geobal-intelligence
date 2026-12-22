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
        <Card>
          <CardHeader>
            <CardTitle>Mandatory Evaluation Protocol</CardTitle>
          </CardHeader>
          <CardContent className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
            {REQUIRED_METRICS.map((metric) => (
              <div
                key={metric}
                className="rounded-input border border-border-subtle bg-canvas px-3 py-2.5 text-sm font-medium text-ink-primary"
              >
                {metric}
              </div>
            ))}
          </CardContent>
        </Card>

        <ConfusionMatrixView data={null} />
      </div>
    </ResearchShell>
  );
}
