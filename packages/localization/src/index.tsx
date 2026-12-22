"use client";

import React, { createContext, useContext, useEffect, useMemo, useState } from "react";
import type { SupportedLocale } from "@geobal/shared-types";
import { LOCALE_LABELS, type TranslationDictionary } from "./types";
import { en } from "./locales/en";
import { ha } from "./locales/ha";
import { yo } from "./locales/yo";
import { ig } from "./locales/ig";
import { fr } from "./locales/fr";

export const DICTIONARIES: Record<SupportedLocale, TranslationDictionary> = {
  en,
  ha,
  yo,
  ig,
  fr
};

export const SUPPORTED_LOCALES: SupportedLocale[] = ["en", "ha", "yo", "ig", "fr"];

export { LOCALE_LABELS, type TranslationDictionary };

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
  const [locale, setLocaleState] = useState<SupportedLocale>(defaultLocale);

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
    setLocaleState(next);
    try {
      window.localStorage.setItem(STORAGE_KEY, next);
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

  return <LocaleContext.Provider value={value}>{children}</LocaleContext.Provider>;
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
