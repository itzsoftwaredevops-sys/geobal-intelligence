"use client";

import React from "react";
import { AlertTriangle, FlaskConical, Info, ServerOff, UserCheck } from "lucide-react";
import type { CropVisionStatus } from "@geobal/shared-types";
import { useTranslation } from "@geobal/localization";
import { Button } from "./Button";
import { Badge } from "./Badge";
import { cn } from "../utils/cn";

export function AiStatusBanner({
  status,
  modelVersion,
  confidencePct,
  onRequestReview,
  className
}: {
  status: CropVisionStatus;
  modelVersion?: string;
  confidencePct?: number | null;
  onRequestReview?: () => void;
  className?: string;
}) {
  const { t, format } = useTranslation();

  const config = {
    NOT_TRAINED: {
      icon: FlaskConical,
      title: t.states.notTrainedTitle,
      body: t.states.notTrainedBody,
      badge: "NOT_TRAINED",
      badgeVariant: "info" as const,
      borderClass: "border-status-info/50",
      textClass: "text-status-info"
    },
    MODEL_UNAVAILABLE: {
      icon: ServerOff,
      title: t.states.modelUnavailableTitle,
      body: t.states.modelUnavailableBody,
      badge: "MODEL_UNAVAILABLE",
      badgeVariant: "warning" as const,
      borderClass: "border-status-warning/50",
      textClass: "text-status-warning"
    },
    UNCERTAIN_HUMAN_REVIEW_REQUIRED: {
      icon: AlertTriangle,
      title: t.states.uncertainTitle,
      body: t.states.uncertainBody,
      badge: "UNCERTAIN",
      badgeVariant: "warning" as const,
      borderClass: "border-status-warning/60",
      textClass: "text-status-warning"
    },
    PREDICTED: {
      icon: Info,
      title: t.states.predictedTitle,
      body: format(t.states.predictedBody, {
        version: modelVersion ?? "unversioned",
        confidence: confidencePct ?? "—"
      }),
      badge: "AI_SCREENING",
      badgeVariant: "healthy" as const,
      borderClass: "border-status-healthy/50",
      textClass: "text-status-healthy"
    }
  }[status];

  const Icon = config.icon;

  return (
    <div
      role="status"
      data-ai-status={status}
      className={cn(
        "flex flex-col gap-3 rounded-card border bg-surface p-4",
        config.borderClass,
        className
      )}
    >
      <div className="flex items-start gap-3">
        <Icon className={cn("mt-0.5 h-5 w-5 shrink-0", config.textClass)} aria-hidden="true" />
        <div className="flex flex-1 flex-col gap-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className={cn("font-display text-sm font-semibold", config.textClass)}>
              {config.title}
            </span>
            <Badge variant={config.badgeVariant}>{config.badge}</Badge>
          </div>
          <p className="text-sm text-ink-primary">{config.body}</p>
        </div>
      </div>
      {onRequestReview && (
        <div>
          <Button variant="outline" size="sm" onClick={onRequestReview}>
            <UserCheck className="h-4 w-4" aria-hidden="true" />
            {t.states.askAgronomist}
          </Button>
        </div>
      )}
    </div>
  );
}
