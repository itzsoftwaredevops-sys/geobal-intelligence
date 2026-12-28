"use client";

import React from "react";
import { useTranslation } from "@geobal/localization";
import type { NdviPoint } from "@geobal/shared-types";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "./Card";
import { SimulatedBadge } from "./SimulatedDataBanner";
import { NdviDisclaimer } from "./NdviDisclaimer";

export function NdviTrendChart({
  title,
  subtitle,
  points,
  isSimulated = false,
  emptyMessage,
  ariaLabel
}: {
  title: string;
  subtitle?: string;
  points: NdviPoint[];
  isSimulated?: boolean;
  emptyMessage?: string;
  ariaLabel?: string;
}) {
  const { t, format } = useTranslation();
  const width = 560;
  const height = 180;
  const padLeft = 36;
  const padRight = 16;
  const padTop = 14;
  const padBottom = 28;
  const chartW = width - padLeft - padRight;
  const chartH = height - padTop - padBottom;

  const validPoints = points
    .map((p, idx) => ({ ...p, idx }))
    .filter((p): p is NdviPoint & { idx: number; ndvi: number } => p.ndvi !== null && !p.cloudMasked);

  const xFor = (idx: number) =>
    points.length <= 1 ? padLeft + chartW / 2 : padLeft + (idx / (points.length - 1)) * chartW;
  const yFor = (val: number) => padTop + (1 - Math.max(0, Math.min(1, val))) * chartH;

  const linePath = validPoints
    .map((p, i) => `${i === 0 ? "M" : "L"} ${xFor(p.idx).toFixed(1)} ${yFor(p.ndvi).toFixed(1)}`)
    .join(" ");

  return (
    <Card>
      <CardHeader className="flex-row items-start justify-between gap-2 space-y-0">
        <div>
          <CardTitle>{title}</CardTitle>
          {subtitle && <CardDescription>{subtitle}</CardDescription>}
        </div>
        {isSimulated && <SimulatedBadge />}
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        {points.length === 0 ? (
          <p className="rounded-input border border-dashed border-border-subtle bg-subtle px-4 py-8 text-center text-sm text-ink-secondary">
            {emptyMessage ?? t.charts.ndviEmpty}
          </p>
        ) : (
          <div className="w-full overflow-x-auto">
            <svg
              viewBox={`0 0 ${width} ${height}`}
              role="img"
              aria-label={ariaLabel ?? format(t.charts.ndviAriaLabel, { title })}
              className="h-auto w-full min-w-[300px]"
            >
              {[0, 0.25, 0.5, 0.75, 1].map((tick) => (
                <g key={tick}>
                  <line
                    x1={padLeft}
                    y1={yFor(tick)}
                    x2={width - padRight}
                    y2={yFor(tick)}
                    stroke="var(--border-subtle)"
                    strokeDasharray={tick === 0 ? undefined : "3 3"}
                  />
                  <text
                    x={padLeft - 6}
                    y={yFor(tick) + 4}
                    textAnchor="end"
                    fontSize="10"
                    fill="var(--text-secondary)"
                  >
                    {tick.toFixed(2)}
                  </text>
                </g>
              ))}

              {linePath && (
                <path
                  d={linePath}
                  fill="none"
                  stroke="var(--status-healthy)"
                  strokeWidth="2.5"
                  strokeLinejoin="round"
                  strokeLinecap="round"
                />
              )}

              {points.map((p, idx) => (
                <g key={p.date}>
                  {p.cloudMasked || p.ndvi === null ? (
                    <circle
                      cx={xFor(idx)}
                      cy={padTop + chartH - 8}
                      r="4"
                      fill="none"
                      stroke="var(--status-warning)"
                      strokeWidth="1.5"
                      strokeDasharray="2 1"
                    />
                  ) : (
                    <circle
                      cx={xFor(idx)}
                      cy={yFor(p.ndvi)}
                      r="4"
                      fill="var(--status-healthy)"
                    />
                  )}
                  <text
                    x={xFor(idx)}
                    y={height - 8}
                    textAnchor="middle"
                    fontSize="10"
                    fill="var(--text-secondary)"
                  >
                    {p.date.slice(5)}
                  </text>
                </g>
              ))}
            </svg>
          </div>
        )}

        <div className="flex flex-wrap items-center gap-4 text-xs text-ink-secondary">
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-status-healthy" aria-hidden="true" />
            {t.charts.ndviValidScl}
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full border border-dashed border-status-warning" aria-hidden="true" />
            {t.charts.ndviCloudMasked}
          </span>
        </div>

        <NdviDisclaimer />
      </CardContent>
    </Card>
  );
}
