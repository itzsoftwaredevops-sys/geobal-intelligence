"use client";

import React from "react";
import { useTranslation } from "@geobal/localization";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "./Card";
import { SimulatedBadge } from "./SimulatedDataBanner";

export interface SeverityBarDatum {
  label: string;
  count: number;
  tone: "healthy" | "warning" | "danger" | "info";
}

const TONE_COLOR = {
  healthy: "bg-status-healthy",
  warning: "bg-status-warning",
  danger: "bg-status-danger",
  info: "bg-status-info"
} as const;

export function SeverityBarChart({
  title,
  subtitle,
  data,
  isSimulated = false,
  emptyMessage,
  ariaLabel
}: {
  title: string;
  subtitle?: string;
  data: SeverityBarDatum[];
  isSimulated?: boolean;
  emptyMessage?: string;
  ariaLabel?: string;
}) {
  const { t, format } = useTranslation();
  const total = data.reduce((acc, item) => acc + item.count, 0);

  return (
    <Card role="region" aria-label={ariaLabel ?? format(t.charts.severityAriaLabel, { title })}>
      <CardHeader className="flex-row items-start justify-between gap-2 space-y-0">
        <div>
          <CardTitle>{title}</CardTitle>
          {subtitle && <CardDescription>{subtitle}</CardDescription>}
        </div>
        {isSimulated && <SimulatedBadge />}
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        {data.length === 0 || total === 0 ? (
          <p className="rounded-input border border-dashed border-border-subtle bg-subtle px-4 py-6 text-center text-sm text-ink-secondary">
            {emptyMessage ?? t.charts.severityEmpty}
          </p>
        ) : (
          data.map((item) => {
            const pct = Math.round((item.count / total) * 100);
            return (
              <div key={item.label} className="flex flex-col gap-1">
                <div className="flex items-center justify-between text-sm">
                  <span className="font-medium text-ink-primary">{item.label}</span>
                  <span className="tabular-nums text-ink-secondary">
                    {item.count} ({pct}%)
                  </span>
                </div>
                <div className="h-2.5 w-full overflow-hidden rounded-full bg-subtle">
                  <div
                    className={`h-full rounded-full ${TONE_COLOR[item.tone]}`}
                    style={{ width: `${pct}%` }}
                    aria-hidden="true"
                  />
                </div>
              </div>
            );
          })
        )}
      </CardContent>
    </Card>
  );
}
