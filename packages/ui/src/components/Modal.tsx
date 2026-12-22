"use client";

import React, { useEffect } from "react";
import { X } from "lucide-react";
import { useTranslation } from "@geobal/localization";
import { cn } from "../utils/cn";

export function Modal({
  open,
  onClose,
  title,
  description,
  children,
  className
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  description?: string;
  children: React.ReactNode;
  className?: string;
}) {
  const { t } = useTranslation();
  const titleId = React.useId();

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        className={cn(
          "w-full max-w-lg rounded-modal border border-border-subtle bg-surface-elevated text-ink-primary",
          className
        )}
      >
        <div className="flex items-start justify-between gap-4 border-b border-border-subtle p-4 sm:p-5">
          <div>
            <h2 id={titleId} className="font-display text-lg font-semibold text-ink-primary">
              {title}
            </h2>
            {description && (
              <p className="mt-1 text-sm text-ink-secondary">{description}</p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label={t.common.close}
            className="inline-flex min-h-[36px] min-w-[36px] items-center justify-center rounded-input border border-border-subtle bg-surface text-ink-primary hover:bg-subtle"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
        <div className="p-4 sm:p-5">{children}</div>
      </div>
    </div>
  );
}
