import React from "react";
import { cn } from "../utils/cn";

export function LoadingSkeleton({
  variant = "card",
  label = "Loading content",
  className
}: {
  variant?: "card" | "table" | "chart" | "map";
  label?: string;
  className?: string;
}) {
  return (
    <div
      role="status"
      aria-busy="true"
      aria-label={label}
      className={cn("animate-pulse rounded-card border border-border-subtle bg-surface p-4", className)}
    >
      {variant === "card" && (
        <div className="flex flex-col gap-3">
          <div className="h-4 w-1/3 rounded bg-subtle" />
          <div className="h-8 w-1/2 rounded bg-subtle" />
          <div className="h-3 w-2/3 rounded bg-subtle" />
        </div>
      )}
      {variant === "table" && (
        <div className="flex flex-col gap-3">
          <div className="h-6 w-full rounded bg-subtle" />
          <div className="h-10 w-full rounded bg-subtle" />
          <div className="h-10 w-full rounded bg-subtle" />
          <div className="h-10 w-full rounded bg-subtle" />
        </div>
      )}
      {variant === "chart" && (
        <div className="flex flex-col gap-3">
          <div className="h-4 w-1/4 rounded bg-subtle" />
          <div className="h-44 w-full rounded bg-subtle" />
        </div>
      )}
      {variant === "map" && (
        <div className="h-80 w-full rounded bg-subtle" />
      )}
      <span className="sr-only">{label}</span>
    </div>
  );
}
