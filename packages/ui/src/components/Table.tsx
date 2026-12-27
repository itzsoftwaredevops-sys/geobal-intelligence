import React from "react";
import { cn } from "../utils/cn";

export function TableContainer({
  className,
  ariaLabel,
  children
}: {
  className?: string;
  ariaLabel?: string;
  children: React.ReactNode;
}) {
  return (
    <div
      className={cn("w-full overflow-x-auto rounded-card border border-border-subtle bg-surface", className)}
      role={ariaLabel ? "region" : undefined}
      aria-label={ariaLabel}
      tabIndex={ariaLabel ? 0 : undefined}
    >
      <table className="w-full min-w-[460px] border-collapse text-left text-sm">
        {children}
      </table>
    </div>
  );
}

export function TableHead({ children }: { children: React.ReactNode }) {
  return <thead className="border-b border-border-subtle bg-subtle">{children}</thead>;
}

export function TableBody({ children }: { children: React.ReactNode }) {
  return <tbody className="divide-y divide-border-subtle">{children}</tbody>;
}

export function TableHeaderCell({
  className,
  children
}: {
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <th
      scope="col"
      className={cn("px-4 py-3 text-xs font-semibold uppercase tracking-wide text-ink-secondary", className)}
    >
      {children}
    </th>
  );
}

export function TableCell({
  className,
  children
}: {
  className?: string;
  children: React.ReactNode;
}) {
  return <td className={cn("px-4 py-3 text-ink-primary", className)}>{children}</td>;
}
