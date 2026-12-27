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
    <Card className={cn("h-full min-w-0", className)}>
      <CardContent className="flex h-full min-w-0 flex-col justify-between gap-2 p-4 sm:p-5">
        <div className="flex flex-wrap items-start justify-between gap-1.5">
          <span className="min-w-0 text-[11px] font-semibold uppercase tracking-[0.07em] leading-snug text-ink-secondary">
            {label}
          </span>
          {provenance && (
            <Badge variant={PROVENANCE_VARIANT[provenance]} className="shrink-0">
              {provenance}
            </Badge>
          )}
        </div>
        <div className="break-words font-display text-xl font-semibold leading-tight tracking-tight text-ink-primary tabular-nums sm:text-[26px]">
          {value ?? "—"}
        </div>
        {sublabel && (
          <p className="text-xs leading-snug text-ink-secondary">{sublabel}</p>
        )}
      </CardContent>
    </Card>
  );
}
