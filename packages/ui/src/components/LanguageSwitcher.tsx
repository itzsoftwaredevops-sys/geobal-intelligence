"use client";

import React from "react";
import { Globe } from "lucide-react";
import { LOCALE_LABELS, SUPPORTED_LOCALES, useTranslation } from "@geobal/localization";
import type { SupportedLocale } from "@geobal/shared-types";
import { cn } from "../utils/cn";

export function LanguageSwitcher({
  className,
  id = "geobal-locale-select"
}: {
  className?: string;
  id?: string;
}) {
  const { locale, setLocale, t } = useTranslation();

  return (
    <div className={cn("inline-flex items-center gap-1.5", className)}>
      <Globe className="h-4 w-4 shrink-0 text-ink-secondary" aria-hidden="true" />
      <label htmlFor={id} className="sr-only">
        {t.common.language}
      </label>
      <select
        id={id}
        value={locale}
        onChange={(e) => setLocale(e.target.value as SupportedLocale)}
        aria-label={t.common.language}
        className="min-h-[36px] rounded-input border border-border-subtle bg-surface px-2 text-sm font-medium text-ink-primary transition-colors hover:bg-subtle"
      >
        {SUPPORTED_LOCALES.map((code) => (
          <option key={code} value={code}>
            {LOCALE_LABELS[code]}
          </option>
        ))}
      </select>
    </div>
  );
}
