"use client";

import React from "react";
import { WifiOff } from "lucide-react";
import { useTranslation } from "@geobal/localization";
import { cn } from "../utils/cn";

export function OfflineStaleBanner({
  lastUpdated,
  className
}: {
  lastUpdated: string;
  className?: string;
}) {
  const { t, format } = useTranslation();

  return (
    <div
      role="status"
      className={cn(
        "flex items-start gap-2.5 rounded-card border border-status-warning/50 bg-subtle px-4 py-3 text-sm",
        className
      )}
    >
      <WifiOff className="mt-0.5 h-4 w-4 shrink-0 text-status-warning" aria-hidden="true" />
      <div className="flex flex-col gap-0.5">
        <span className="font-semibold text-status-warning">{t.states.offlineBannerTitle}</span>
        <span className="text-ink-primary">
          {format(t.states.offlineBannerBody, { timestamp: lastUpdated })}
        </span>
      </div>
    </div>
  );
}
