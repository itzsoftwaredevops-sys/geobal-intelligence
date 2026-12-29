"use client";

import React from "react";
import { Globe } from "lucide-react";
import {
  PUBLIC_LOCALE_LABELS,
  PUBLIC_SUPPORTED_LOCALES,
  usePublicTranslation
} from "@geobal/localization/public";
import type { SupportedLocale } from "@geobal/shared-types";
import { cn } from "../utils/cn";

export function PublicLanguageSwitcher({
  className,
  id = "geobal-public-locale-select"
}: {
  className?: string;
  id?: string;
}) {
  const { locale, setLocale, t } = usePublicTranslation();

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
        className="min-h-[36px] rounded-input border border-border-subtle bg-surface px-2 text-sm font-medium text-ink-primary transition-colors hover:bg-subtle focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#B4E9C4]"
      >
        {PUBLIC_SUPPORTED_LOCALES.map((code) => (
          <option key={code} value={code}>
            {PUBLIC_LOCALE_LABELS[code]}
          </option>
        ))}
      </select>
    </div>
  );
}
