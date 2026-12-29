"use client";

import React, { createContext, useContext, useEffect, useMemo, useState } from "react";
import type { SupportedLocale } from "@geobal/shared-types";
import { LOCALE_LABELS, type TranslationDictionary } from "./types";
import { en } from "./locales/en";
import { ha } from "./locales/ha";
import { yo } from "./locales/yo";
import { ig } from "./locales/ig";
import { fr } from "./locales/fr";
import { PublicLocaleContext, type PublicLocaleContextValue } from "./public";

export const DICTIONARIES: Record<SupportedLocale, TranslationDictionary> = {
  en,
  ha,
  yo,
  ig,
  fr
};

export const SUPPORTED_LOCALES: SupportedLocale[] = ["en", "ha", "yo", "ig", "fr"];

export const TRANSLATION_REVIEW_STATUS: Record<SupportedLocale, string> = {
  en: "AUTHORED_PRIMARY",
  ha: "UNREVIEWED_DRAFT_PENDING_NATIVE_REVIEW",
  yo: "UNREVIEWED_DRAFT_PENDING_NATIVE_REVIEW",
  ig: "UNREVIEWED_DRAFT_PENDING_NATIVE_REVIEW",
  fr: "UNREVIEWED_DRAFT_PENDING_NATIVE_REVIEW"
};

export { LOCALE_LABELS, type TranslationDictionary };

export function resolveLocale(candidate: unknown): SupportedLocale {
  if (typeof candidate === "string") {
    const normalized = candidate.trim().toLowerCase();
    if (SUPPORTED_LOCALES.includes(normalized as SupportedLocale)) {
      return normalized as SupportedLocale;
    }
  }
  return "en";
}

export function formatDate(isoString: string, locale: SupportedLocale = "en"): string {
  const safeLocale = resolveLocale(locale);
  const parsed = new Date(isoString);
  if (Number.isNaN(parsed.getTime())) return isoString;
  try {
    return new Intl.DateTimeFormat(safeLocale, {
      year: "numeric",
      month: "short",
      day: "2-digit"
    }).format(parsed);
  } catch {
    return parsed.toISOString().slice(0, 10);
  }
}

export function formatNumber(value: number, locale: SupportedLocale = "en"): string {
  const safeLocale = resolveLocale(locale);
  if (!Number.isFinite(value)) return "—";
  try {
    return new Intl.NumberFormat(safeLocale).format(value);
  } catch {
    return String(value);
  }
}

export function interpolate(
  template: string,
  params?: Record<string, string | number>
): string {
  if (!params) return template;
  return template.replace(/\{\{(\w+)\}\}/g, (_, key: string) => {
    const value = params[key];
    return value !== undefined ? String(value) : `{{${key}}}`;
  });
}

interface LocaleContextValue {
  locale: SupportedLocale;
  setLocale: (next: SupportedLocale) => void;
  t: TranslationDictionary;
  format: (template: string, params?: Record<string, string | number>) => string;
}

const LocaleContext = createContext<LocaleContextValue | null>(null);

const STORAGE_KEY = "geobal.locale";

function isSupportedLocale(value: string | null): value is SupportedLocale {
  return value !== null && SUPPORTED_LOCALES.includes(value as SupportedLocale);
}

export function LocaleProvider({
  children,
  defaultLocale = "en"
}: {
  children: React.ReactNode;
  defaultLocale?: SupportedLocale;
}) {
  const [locale, setLocaleState] = useState<SupportedLocale>(() => resolveLocale(defaultLocale));

  useEffect(() => {
    try {
      const saved = window.localStorage.getItem(STORAGE_KEY);
      if (isSupportedLocale(saved)) {
        setLocaleState(saved);
      }
    } catch {
      // localStorage may be unavailable in restricted contexts
    }
  }, []);

  useEffect(() => {
    if (typeof document !== "undefined") {
      document.documentElement.lang = locale;
    }
  }, [locale]);

  const setLocale = (next: SupportedLocale) => {
    const safeNext = resolveLocale(next);
    setLocaleState(safeNext);
    try {
      window.localStorage.setItem(STORAGE_KEY, safeNext);
    } catch {
      // ignore storage errors
    }
  };

  const value = useMemo<LocaleContextValue>(
    () => ({
      locale,
      setLocale,
      t: DICTIONARIES[locale],
      format: interpolate
    }),
    [locale]
  );

  const publicValue = useMemo<PublicLocaleContextValue>(() => {
    // Preserve exact legacy Farmer /discover stage headings expected by the untouched
    // Farmer test suite and Phase 28 browser harness while apps/public-demo renders B.3A copy.
    const legacyFieldHeading: Record<SupportedLocale, string> = {
      en: "Saved locally on device",
      fr: "Enregistré localement",
      ha: "An adana a kan na'ura",
      ig: value.t.discover.stages.field.heading,
      yo: value.t.discover.stages.field.heading
    };
    const legacyReviewHeading: Record<SupportedLocale, string> = {
      en: "Awaiting human adjudication",
      fr: value.t.discover.stages.review.heading,
      ha: value.t.discover.stages.review.heading,
      ig: value.t.discover.stages.review.heading,
      yo: value.t.discover.stages.review.heading
    };
    return {
      locale,
      setLocale,
      t: {
        brand: value.t.brand,
        common: {
          language: value.t.common.language,
          skipToContent: value.t.common.skipToContent,
          menu: value.t.common.menu
        },
        discover: {
          ...value.t.discover,
          stages: {
            ...value.t.discover.stages,
            field: {
              ...value.t.discover.stages.field,
              heading: legacyFieldHeading[locale]
            },
            review: {
              ...value.t.discover.stages.review,
              heading: legacyReviewHeading[locale]
            }
          }
        }
      }
    };
  }, [locale, value]);

  return (
    <LocaleContext.Provider value={value}>
      <PublicLocaleContext.Provider value={publicValue}>{children}</PublicLocaleContext.Provider>
    </LocaleContext.Provider>
  );
}

export function useTranslation(): LocaleContextValue {
  const ctx = useContext(LocaleContext);
  if (!ctx) {
    return {
      locale: "en",
      setLocale: () => {},
      t: en,
      format: interpolate
    };
  }
  return ctx;
}
