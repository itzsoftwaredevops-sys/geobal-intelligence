import React from "react";
import { cn } from "../utils/cn";

export function GeobalLogo({
  className,
  showWordmark = false,
  subtitle,
  variant = "tile",
  size = "md"
}: {
  className?: string;
  showWordmark?: boolean;
  subtitle?: string;
  variant?: "tile" | "blend";
  size?: "sm" | "md" | "lg";
}) {
  const boxSize =
    size === "sm" ? "h-8 w-8" : size === "lg" ? "h-12 w-12" : "h-9 w-9";

  return (
    <div className={cn("inline-flex items-center gap-2.5", className)}>
      <span
        className={cn(
          "relative block shrink-0 overflow-hidden",
          boxSize,
          variant === "tile"
            ? "rounded-input bg-[#051916] ring-1 ring-white/10 dark:rounded-full dark:bg-transparent dark:ring-0 dark:mix-blend-screen"
            : "rounded-full mix-blend-screen"
        )}
      >
        <img
          src="/brand/geobal-icon.webp"
          alt={showWordmark ? "" : "GEOBAL INTELLIGENCE"}
          width={256}
          height={256}
          decoding="async"
          className={cn(
            "pointer-events-none block h-[146%] w-[146%] max-w-none -translate-x-[15.75%] -translate-y-[15.75%] object-cover",
            variant === "tile" ? "mix-blend-screen dark:mix-blend-normal" : ""
          )}
        />
      </span>
      {showWordmark && (
        <div className="flex flex-col leading-none">
          <span className="font-display text-sm font-bold tracking-[0.12em]">
            GEOBAL
          </span>
          <span className="mt-1 text-[10px] font-medium uppercase tracking-[0.22em] opacity-80">
            {subtitle ?? "INTELLIGENCE"}
          </span>
        </div>
      )}
    </div>
  );
}
