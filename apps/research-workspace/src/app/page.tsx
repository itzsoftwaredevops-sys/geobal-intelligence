"use client";

import React from "react";
import { useTranslation } from "@geobal/localization";
import {
  Badge,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
  MetricCard,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableHeaderCell
} from "@geobal/ui";
import { ResearchShell } from "@/components/ResearchShell";
import { MODEL_REGISTRY_BASELINE } from "@/lib/registryData";

export default function ResearchModelsPage() {
  const { t } = useTranslation();

  return (
    <ResearchShell pageTitle={t.nav.models}>
      <div className="flex flex-col gap-6">
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-card border-l-4 border-status-warning bg-surface px-4 py-3 text-sm text-ink-primary ring-1 ring-border-subtle">
          <span>
            <strong>Scientific Baseline:</strong> CropVision production status is{" "}
            <code className="font-mono text-xs font-semibold">NOT_TRAINED</code>. No datasets have
            been downloaded, trained, signed, or promoted.
          </span>
          <Badge variant="warning">NOT_TRAINED</Badge>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <MetricCard
            label="Trained Models"
            value={0}
            sublabel="Honest baseline — NOT_TRAINED"
            provenance="OBSERVED"
          />
          <MetricCard
            label="Downloaded Datasets"
            value="0 B"
            sublabel="License verification required first"
            provenance="OBSERVED"
          />
          <MetricCard
            label="Independent Eval Runs"
            value={0}
            sublabel="Zero fabricated metrics"
            provenance="OBSERVED"
          />
        </div>

        {/* Mobile-friendly cards exposing Engine, Scope & Lifecycle together (no horizontal clip) */}
        <div className="flex flex-col gap-3 md:hidden" aria-label="Model registry list">
          {MODEL_REGISTRY_BASELINE.map((row) => (
            <Card key={`mob-${row.id}`}>
              <CardContent className="flex flex-col gap-2.5 p-4 text-sm">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="min-w-0">
                    <p className="font-semibold text-ink-primary">{row.engine}</p>
                    <p className="text-xs text-ink-secondary">{row.scope}</p>
                  </div>
                  <Badge variant="info" className="shrink-0">{row.lifecycleStage}</Badge>
                </div>
                <dl className="grid grid-cols-3 gap-2 border-t border-border-subtle pt-2.5 text-xs">
                  <div>
                    <dt className="text-ink-secondary">Version</dt>
                    <dd className="font-mono text-ink-primary">{row.modelVersion}</dd>
                  </div>
                  <div>
                    <dt className="text-ink-secondary">Macro F1</dt>
                    <dd className="tabular-nums text-ink-primary">{row.macroF1 ?? "—"}</dd>
                  </div>
                  <div>
                    <dt className="text-ink-secondary">Accuracy</dt>
                    <dd className="tabular-nums text-ink-primary">{row.accuracy ?? "—"}</dd>
                  </div>
                </dl>
                <p className="text-xs text-ink-secondary">
                  <strong className="text-ink-primary">Independent Eval:</strong> {row.independentEvalStatus}
                </p>
              </CardContent>
            </Card>
          ))}
        </div>

        <div className="hidden md:block">
          <TableContainer ariaLabel="Model registry comparison table">
            <TableHead>
              <tr>
                <TableHeaderCell>Engine</TableHeaderCell>
                <TableHeaderCell>Scope</TableHeaderCell>
                <TableHeaderCell>Version</TableHeaderCell>
                <TableHeaderCell>Lifecycle</TableHeaderCell>
                <TableHeaderCell>Macro F1</TableHeaderCell>
                <TableHeaderCell>Accuracy</TableHeaderCell>
                <TableHeaderCell>Independent Eval</TableHeaderCell>
              </tr>
            </TableHead>
            <TableBody>
              {MODEL_REGISTRY_BASELINE.map((row) => (
                <tr key={row.id}>
                  <TableCell className="font-semibold">{row.engine}</TableCell>
                  <TableCell>{row.scope}</TableCell>
                  <TableCell className="font-mono text-xs">{row.modelVersion}</TableCell>
                  <TableCell>
                    <Badge variant="info">{row.lifecycleStage}</Badge>
                  </TableCell>
                  <TableCell className="tabular-nums">{row.macroF1 ?? "—"}</TableCell>
                  <TableCell className="tabular-nums">{row.accuracy ?? "—"}</TableCell>
                  <TableCell>{row.independentEvalStatus}</TableCell>
                </tr>
              ))}
            </TableBody>
          </TableContainer>
        </div>

        <Card>
          <CardHeader>
            <CardTitle>Promotion Gates</CardTitle>
            <CardDescription>
              EXPERIMENT → CANDIDATE → STAGING (Shadow) → PRODUCTION (requires external validation, agronomist sign-off, and MFA approval).
            </CardDescription>
          </CardHeader>
          <CardContent>
            <EmptyState
              title="No training experiments logged"
              description="MLflow-tracked training runs will appear here once dataset licenses are verified, operational holds are lifted, and authorized training pipelines execute on approved compute."
            />
          </CardContent>
        </Card>
      </div>
    </ResearchShell>
  );
}
