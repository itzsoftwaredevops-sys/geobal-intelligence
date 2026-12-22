import React from "react";
import { cn } from "../utils/cn";

export type BadgeVariant =
  | "healthy"
  | "warning"
  | "danger"
  | "info"
  | "simulated"
  | "neutral";

const BADGE_CLASSES: Record<BadgeVariant, string> = {
  healthy: "border-status-healthy/40 bg-subtle text-status-healthy",
  warning: "border-status-warning/40 bg-subtle text-status-warning",
  danger: "border-status-danger/40 bg-subtle text-status-danger",
  info: "border-status-info/40 bg-subtle text-status-info",
  simulated: "border-status-simulated/40 bg-subtle text-status-simulated",
  neutral: "border-border-subtle bg-subtle text-ink-secondary"
};

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: BadgeVariant;
}

export function Badge({
  variant = "neutral",
  className,
  ...props
}: BadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-semibold leading-tight",
        BADGE_CLASSES[variant],
        className
      )}
      {...props}
    />
  );
}
