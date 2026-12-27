import React from "react";
import { cn } from "../utils/cn";

export type ButtonVariant = "primary" | "secondary" | "outline" | "ghost" | "danger";
export type ButtonSize = "sm" | "md" | "lg" | "touch";

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
}

const VARIANT_CLASSES: Record<ButtonVariant, string> = {
  primary:
    "bg-brand-primary text-brand-primary-fg border border-transparent hover:opacity-90",
  secondary:
    "bg-subtle text-ink-primary border border-border-subtle hover:border-brand-primary/40",
  outline:
    "bg-surface text-ink-primary border border-border-subtle hover:bg-subtle hover:border-brand-primary/40",
  ghost:
    "bg-transparent text-ink-primary border border-transparent hover:bg-subtle",
  danger:
    "bg-status-danger text-brand-primary-fg border border-transparent hover:opacity-90"
};

const SIZE_CLASSES: Record<ButtonSize, string> = {
  sm: "min-h-[34px] px-3 text-sm",
  md: "min-h-[40px] px-4 text-sm",
  lg: "min-h-[44px] px-5 text-base",
  touch: "min-h-[48px] min-w-[48px] px-5 text-base"
};

export function Button({
  variant = "primary",
  size = "md",
  type = "button",
  className,
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      className={cn(
        "inline-flex items-center justify-center gap-2 rounded-input font-medium transition-opacity disabled:cursor-not-allowed disabled:opacity-50",
        VARIANT_CLASSES[variant],
        SIZE_CLASSES[size],
        className
      )}
      {...props}
    />
  );
}
