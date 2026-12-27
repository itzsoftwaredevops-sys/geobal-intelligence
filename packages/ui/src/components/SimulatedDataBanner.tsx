"use client";

import React from "react";
import { Beaker } from "lucide-react";
import { useTranslation } from "@geobal/localization";
import { Badge } from "./Badge";
import { cn } from "../utils/cn";

export function SimulatedBadge({ className }: { className?: string }) {
  const { t } = useTranslation();
  return (
    <Badge variant="simulated" className={className}>
      {t.states.simulatedBadge}
    </Badge>
  );
}

export function SimulatedDataBanner({ className }: { className?: string }) {
  const { t } = useTranslation();

  return (
    <div
      role="note"
      data-simulated-banner="true"
      data-is-simulated="true"
      className={cn(
        "flex items-center gap-2.5 border-b border-status-simulated/40 bg-subtle px-4 py-2 text-xs sm:text-sm",
        className
      )}
    >
      <Beaker className="h-4 w-4 shrink-0 text-status-simulated" aria-hidden="true" />
      <p className="text-ink-primary">
        <strong className="font-semibold text-status-simulated">
          {t.states.simulatedBannerTitle}:
        </strong>{" "}
        {t.states.simulatedBannerBody}
      </p>
    </div>
  );
}
