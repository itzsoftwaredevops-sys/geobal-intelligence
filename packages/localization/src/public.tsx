"use client";

import React, { createContext, useContext, useEffect, useMemo, useState } from "react";
import type { SupportedLocale } from "@geobal/shared-types";
import { PUBLIC_LOCALE_LABELS, type PublicTranslationDictionary } from "./publicTypes";
import { publicEn } from "./publicLocales/en";
import { publicHa } from "./publicLocales/ha";
import { publicYo } from "./publicLocales/yo";
import { publicIg } from "./publicLocales/ig";
import { publicFr } from "./publicLocales/fr";

export const PUBLIC_DICTIONARIES: Record<SupportedLocale, PublicTranslationDictionary> = {
  en: publicEn,
  ha: publicHa,
  yo: publicYo,
  ig: publicIg,
  fr: publicFr
};

export const PUBLIC_SUPPORTED_LOCALES: SupportedLocale[] = ["en", "ha", "yo", "ig", "fr"];

export const PUBLIC_TRANSLATION_REVIEW_STATUS: Record<SupportedLocale, string> = {
  en: "AUTHORED_PRIMARY",
  ha: "UNREVIEWED_DRAFT_PENDING_NATIVE_REVIEW",
  yo: "UNREVIEWED_DRAFT_PENDING_NATIVE_REVIEW",
  ig: "UNREVIEWED_DRAFT_PENDING_NATIVE_REVIEW",
  fr: "UNREVIEWED_DRAFT_PENDING_NATIVE_REVIEW"
};

export { PUBLIC_LOCALE_LABELS, type PublicTranslationDictionary };

export function resolvePublicLocale(candidate: unknown): SupportedLocale {
  if (typeof candidate === "string") {
    const normalized = candidate.trim().toLowerCase();
    if (PUBLIC_SUPPORTED_LOCALES.includes(normalized as SupportedLocale)) {
      return normalized as SupportedLocale;
    }
  }
  return "en";
}

export interface PublicLocaleContextValue {
  locale: SupportedLocale;
  setLocale: (next: SupportedLocale) => void;
  t: PublicTranslationDictionary;
}

/**
 * Shared context bridged by LocaleProvider (full apps) and provided directly
 * by PublicLocaleProvider (isolated static public demo) so Farmer keeps one
 * single live locale state without pulling operational copy into public-demo.
 */
export const PublicLocaleContext = createContext<PublicLocaleContextValue | null>(null);

const PUBLIC_LOCALE_STORAGE_KEY = "geobal.locale";

function isSupportedPublicLocale(value: string | null): value is SupportedLocale {
  return value !== null && PUBLIC_SUPPORTED_LOCALES.includes(value as SupportedLocale);
}

export function PublicLocaleProvider({
  children,
  defaultLocale = "en"
}: {
  children: React.ReactNode;
  defaultLocale?: SupportedLocale;
}) {
  const [locale, setLocaleState] = useState<SupportedLocale>(() => resolvePublicLocale(defaultLocale));

  useEffect(() => {
    try {
      const saved = window.localStorage.getItem(PUBLIC_LOCALE_STORAGE_KEY);
      if (isSupportedPublicLocale(saved)) {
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
    const safeNext = resolvePublicLocale(next);
    setLocaleState(safeNext);
    try {
      window.localStorage.setItem(PUBLIC_LOCALE_STORAGE_KEY, safeNext);
    } catch {
      // ignore storage errors
    }
  };

  const value = useMemo<PublicLocaleContextValue>(
    () => ({
      locale,
      setLocale,
      t: PUBLIC_DICTIONARIES[locale]
    }),
    [locale]
  );

  return <PublicLocaleContext.Provider value={value}>{children}</PublicLocaleContext.Provider>;
}

export function usePublicTranslation(): PublicLocaleContextValue {
  const ctx = useContext(PublicLocaleContext);
  if (!ctx) {
    return {
      locale: "en",
      setLocale: () => {},
      t: publicEn
    };
  }
  return ctx;
}
