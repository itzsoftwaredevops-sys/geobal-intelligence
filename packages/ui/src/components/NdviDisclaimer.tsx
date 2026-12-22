"use client";

import React from "react";
import { Info } from "lucide-react";
import { useTranslation } from "@geobal/localization";
import { cn } from "../utils/cn";

export function NdviDisclaimer({ className }: { className?: string }) {
  const { t } = useTranslation();

  return (
    <p
      role="note"
      className={cn(
        "flex items-start gap-2 rounded-input border border-status-info/30 bg-subtle px-3 py-2 text-xs text-ink-primary",
        className
      )}
    >
      <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-status-info" aria-hidden="true" />
      <span>
        <strong className="font-semibold text-status-info">{t.states.ndviDisclaimerTitle}:</strong>{" "}
        {t.states.ndviDisclaimerBody}
      </span>
    </p>
  );
}
