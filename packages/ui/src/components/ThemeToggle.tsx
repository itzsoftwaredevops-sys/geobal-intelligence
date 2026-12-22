"use client";

import React from "react";
import { Moon, Sun } from "lucide-react";
import { useTranslation } from "@geobal/localization";
import { useTheme } from "./ThemeProvider";
import { cn } from "../utils/cn";

export function ThemeToggle({ className }: { className?: string }) {
  const { theme, toggleTheme } = useTheme();
  const { t } = useTranslation();
  const isDark = theme === "dark";

  return (
    <button
      type="button"
      onClick={toggleTheme}
      aria-label={isDark ? t.common.themeLight : t.common.themeDark}
      aria-pressed={isDark}
      className={cn(
        "inline-flex min-h-[36px] min-w-[36px] items-center justify-center gap-1.5 rounded-input border border-border-subtle bg-surface px-2.5 text-sm font-medium text-ink-primary transition-colors hover:bg-subtle",
        className
      )}
    >
      {isDark ? <Sun className="h-4 w-4" aria-hidden="true" /> : <Moon className="h-4 w-4" aria-hidden="true" />}
      <span className="hidden sm:inline">{isDark ? t.common.themeLight : t.common.themeDark}</span>
    </button>
  );
}
