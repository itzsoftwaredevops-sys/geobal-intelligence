import React from "react";
import { cn } from "../utils/cn";

export function GeobalLogo({
  className,
  showWordmark = false,
  subtitle
}: {
  className?: string;
  showWordmark?: boolean;
  subtitle?: string;
}) {
  return (
    <div className={cn("inline-flex items-center gap-2.5", className)}>
      <svg
        width="32"
        height="32"
        viewBox="0 0 32 32"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
        className="shrink-0"
      >
        <rect width="32" height="32" rx="8" fill="#10291F" />
        <circle cx="16" cy="16" r="10.5" stroke="#45A56B" strokeWidth="1.5" strokeOpacity="0.65" />
        <path
          d="M16 7.5C11.5 11.2 10.5 16.4 13.4 21.3C14.1 22.5 15 23.5 16 24.5C17 23.5 17.9 22.5 18.6 21.3C21.5 16.4 20.5 11.2 16 7.5Z"
          fill="#45A56B"
          fillOpacity="0.9"
        />
        <path d="M16 10.5V23.5" stroke="#10291F" strokeWidth="1.4" strokeLinecap="round" />
        <path d="M16 15.5L13 13.2" stroke="#10291F" strokeWidth="1.2" strokeLinecap="round" />
        <path d="M16 18.5L19 16.2" stroke="#10291F" strokeWidth="1.2" strokeLinecap="round" />
        <circle cx="23.5" cy="9.5" r="2.2" fill="#D6A84B" />
      </svg>
      {showWordmark && (
        <div className="flex flex-col leading-tight">
          <span className="font-display text-sm font-bold tracking-wide">GEOBAL</span>
          {subtitle && (
            <span className="text-[11px] font-medium tracking-wider opacity-80">{subtitle}</span>
          )}
        </div>
      )}
    </div>
  );
}
