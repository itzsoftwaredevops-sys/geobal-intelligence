"use client";

import React, { useState } from "react";
import { CheckCircle2, HelpCircle, RefreshCw, XCircle } from "lucide-react";
import { useTranslation } from "@geobal/localization";
import type { ExpertReviewDecision } from "@geobal/shared-types";
import {
  AiStatusBanner,
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Input,
  NdviDisclaimer,
  SimulatedBadge
} from "@geobal/ui";
import { OperationsShell } from "@/components/OperationsShell";
import { SIMULATED_OBSERVATIONS } from "@/lib/demoData";

export default function SurveillanceWorkbenchPage() {
  const { t } = useTranslation();
  const [selectedId, setSelectedId] = useState(SIMULATED_OBSERVATIONS[0]?.id ?? "");
  const [reviewNotes, setReviewNotes] = useState("");
  const [decisionLog, setDecisionLog] = useState<Record<string, ExpertReviewDecision>>({});

  const activeObs =
    SIMULATED_OBSERVATIONS.find((o) => o.id === selectedId) ?? SIMULATED_OBSERVATIONS[0];

  const recordDecision = (decision: ExpertReviewDecision) => {
    if (!activeObs) return;
    setDecisionLog((prev) => ({ ...prev, [activeObs.id]: decision }));
  };

  return (
    <OperationsShell pageTitle="Expert Verification Workbench" showSimulatedBanner>
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left Queue */}
        <section aria-label="Observation review queue" className="flex flex-col gap-3 lg:col-span-4">
          {SIMULATED_OBSERVATIONS.map((obs) => {
            const isSelected = obs.id === activeObs?.id;
            const localDecision = decisionLog[obs.id];
            return (
              <button
                key={obs.id}
                type="button"
                aria-pressed={isSelected}
                onClick={() => setSelectedId(obs.id)}
                className={`flex flex-col gap-1.5 rounded-card border p-4 text-left transition-colors ${
                  isSelected
                    ? "border-brand-primary bg-surface"
                    : "border-border-subtle bg-surface hover:bg-subtle"
                }`}
              >
                <div className="flex w-full items-center justify-between gap-2">
                  <span className="font-semibold text-ink-primary">{obs.fieldName}</span>
                  <SimulatedBadge />
                </div>
                <span className="text-xs text-ink-secondary">
                  {t.crops[obs.crop]} · {obs.region} · Quality {Math.round(obs.imageQualityScore * 100)}%
                </span>
                <div className="flex flex-wrap items-center gap-1.5 pt-1">
                  <Badge variant={obs.severity === "high" ? "danger" : obs.severity === "moderate" ? "warning" : "healthy"}>
                    {obs.severity}
                  </Badge>
                  <Badge variant="info">{obs.diagnosisStatus}</Badge>
                  {localDecision && <Badge variant="healthy">Reviewed: {localDecision}</Badge>}
                </div>
              </button>
            );
          })}
        </section>

        {/* Right Detail Pane */}
        {activeObs && (
          <section aria-label="Observation detail" className="flex flex-col gap-4 lg:col-span-8">
            <Card>
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <CardTitle>{activeObs.fieldName}</CardTitle>
                    <CardDescription>
                      {activeObs.farmName} · Submitted by {activeObs.submittedBy} · {activeObs.observedAt}
                    </CardDescription>
                  </div>
                  <SimulatedBadge />
                </div>
              </CardHeader>
              <CardContent className="flex flex-col gap-4">
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                  <div className="rounded-input border border-border-subtle bg-canvas p-3 text-sm">
                    <span className="text-xs text-ink-secondary">Current Status</span>
                    <p className="mt-1 font-semibold text-ink-primary">{activeObs.diagnosisStatus}</p>
                    <p className="text-xs text-ink-secondary">Not expert-confirmed yet</p>
                  </div>
                  <div className="rounded-input border border-border-subtle bg-canvas p-3 text-sm">
                    <span className="text-xs text-ink-secondary">Image Quality</span>
                    <p className="mt-1 font-semibold tabular-nums text-ink-primary">
                      {Math.round(activeObs.imageQualityScore * 100)}%
                    </p>
                    <p className="text-xs text-ink-secondary">Image quality gate (Pillow)</p>
                  </div>
                  <div className="rounded-input border border-border-subtle bg-canvas p-3 text-sm">
                    <span className="text-xs text-ink-secondary">Last NDVI (SCL ≥ 70%)</span>
                    <p className="mt-1 font-semibold tabular-nums text-ink-primary">
                      {activeObs.linkedNdvi !== null ? activeObs.linkedNdvi.toFixed(2) : "Cloud-masked"}
                    </p>
                    <p className="text-xs text-ink-secondary">{activeObs.linkedWeatherSummary}</p>
                  </div>
                </div>

                <div>
                  <h4 className="text-sm font-semibold text-ink-primary">Reported Symptom Summary</h4>
                  <p className="mt-1 text-sm text-ink-secondary">{activeObs.symptomSummary}</p>
                </div>

                <AiStatusBanner
                  status={activeObs.cropVisionStatus}
                  confidencePct={activeObs.confidencePct}
                />

                <NdviDisclaimer />

                <div className="flex flex-col gap-3 rounded-card border border-border-subtle bg-canvas p-4">
                  <h4 className="font-display text-base font-semibold text-ink-primary">
                    Agronomist Verification Decision (Local UI Preview)
                  </h4>
                  <Input
                    label="Clinical / field review notes"
                    value={reviewNotes}
                    onChange={(e) => setReviewNotes(e.target.value)}
                    placeholder="Record verified observations or reasons for reclassification..."
                  />
                  <div className="flex flex-wrap gap-2">
                    <Button variant="primary" size="sm" onClick={() => recordDecision("CONFIRM")}>
                      <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                      Confirm
                    </Button>
                    <Button variant="secondary" size="sm" onClick={() => recordDecision("RECLASSIFY")}>
                      <RefreshCw className="h-4 w-4" aria-hidden="true" />
                      Reclassify
                    </Button>
                    <Button variant="outline" size="sm" onClick={() => recordDecision("NEEDS_MORE_DATA")}>
                      <HelpCircle className="h-4 w-4" aria-hidden="true" />
                      Request More Photos
                    </Button>
                    <Button variant="danger" size="sm" onClick={() => recordDecision("REJECT")}>
                      <XCircle className="h-4 w-4" aria-hidden="true" />
                      Reject
                    </Button>
                  </div>
                  {decisionLog[activeObs.id] && (
                    <p role="status" className="text-xs font-medium text-status-healthy">
                      Local preview decision recorded: <strong>{decisionLog[activeObs.id]}</strong>. Server-persisted audit reviews require an authenticated API session (/api/v1/diagnoses).
                    </p>
                  )}
                </div>
              </CardContent>
            </Card>
          </section>
        )}
      </div>
    </OperationsShell>
  );
}
