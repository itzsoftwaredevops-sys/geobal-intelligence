import React from "react";
import type { ProvenanceClass } from "@geobal/shared-types";
import { Badge, type BadgeVariant } from "./Badge";
import { Card, CardContent } from "./Card";
import { cn } from "../utils/cn";

const PROVENANCE_VARIANT: Record<ProvenanceClass, BadgeVariant> = {
  OBSERVED: "healthy",
  MODEL_ESTIMATE: "info",
  FORECAST: "warning",
  SIMULATED: "simulated"
};

export function MetricCard({
  label,
  value,
  sublabel,
  provenance,
  className
}: {
  label: string;
  value: string | number | null;
  sublabel?: string;
  provenance?: ProvenanceClass;
  className?: string;
}) {
  return (
    <Card className={cn("h-full", className)}>
      <CardContent className="flex h-full flex-col justify-between gap-2 p-4 sm:p-5">
        <div className="flex items-start justify-between gap-2">
          <span className="text-sm font-medium text-ink-secondary">{label}</span>
          {provenance && (
            <Badge variant={PROVENANCE_VARIANT[provenance]}>{provenance}</Badge>
          )}
        </div>
        <div className="font-display text-2xl font-bold tracking-tight text-ink-primary tabular-nums sm:text-3xl">
          {value ?? "—"}
        </div>
        {sublabel && (
          <p className="text-xs text-ink-secondary">{sublabel}</p>
        )}
      </CardContent>
    </Card>
  );
}
