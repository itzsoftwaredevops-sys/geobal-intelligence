"use client";

import React, { useState } from "react";
import { AlertCircle, ChevronDown, ChevronUp, RotateCcw } from "lucide-react";
import { useTranslation } from "@geobal/localization";
import { Button } from "./Button";
import { cn } from "../utils/cn";

export function ErrorState({
  title,
  message,
  requestId,
  onRetry,
  className
}: {
  title?: string;
  message: string;
  requestId?: string;
  onRetry?: () => void;
  className?: string;
}) {
  const { t } = useTranslation();
  const [showDetails, setShowDetails] = useState(false);

  return (
    <div
      role="alert"
      className={cn(
        "flex flex-col gap-3 rounded-card border border-status-danger/40 bg-surface p-5",
        className
      )}
    >
      <div className="flex items-start gap-3">
        <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-status-danger" aria-hidden="true" />
        <div className="flex flex-1 flex-col gap-1">
          <h3 className="font-display text-base font-semibold text-status-danger">
            {title ?? t.common.errorTitle}
          </h3>
          <p className="text-sm text-ink-primary">{message}</p>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        {onRetry && (
          <Button variant="outline" size="sm" onClick={onRetry}>
            <RotateCcw className="h-4 w-4" aria-hidden="true" />
            {t.common.retry}
          </Button>
        )}
        {requestId && (
          <button
            type="button"
            onClick={() => setShowDetails((prev) => !prev)}
            aria-expanded={showDetails}
            className="inline-flex min-h-[34px] items-center gap-1 rounded-input px-2.5 text-xs font-medium text-ink-secondary hover:bg-subtle hover:text-ink-primary"
          >
            {t.common.requestIdLabel}
            {showDetails ? (
              <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
            ) : (
              <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
            )}
          </button>
        )}
      </div>

      {requestId && showDetails && (
        <div className="rounded-input border border-border-subtle bg-subtle px-3 py-2 font-mono text-xs text-ink-primary">
          {requestId}
        </div>
      )}
    </div>
  );
}
