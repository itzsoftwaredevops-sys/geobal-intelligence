"use client";

import React from "react";
import { cn } from "../utils/cn";

export interface TabItem {
  id: string;
  label: string;
  content: React.ReactNode;
}

export function Tabs({
  items,
  activeId,
  onChange,
  ariaLabel
}: {
  items: TabItem[];
  activeId: string;
  onChange: (id: string) => void;
  ariaLabel: string;
}) {
  const activeItem = items.find((item) => item.id === activeId) ?? items[0];

  return (
    <div className="flex flex-col gap-4">
      <div
        role="tablist"
        aria-label={ariaLabel}
        className="flex flex-wrap gap-1 rounded-input border border-border-subtle bg-subtle p-1"
      >
        {items.map((item) => {
          const isActive = item.id === activeItem?.id;
          return (
            <button
              key={item.id}
              type="button"
              role="tab"
              aria-selected={isActive}
              aria-controls={`panel-${item.id}`}
              id={`tab-${item.id}`}
              onClick={() => onChange(item.id)}
              className={cn(
                "min-h-[38px] rounded-[4px] px-3 text-sm font-medium transition-colors",
                isActive
                  ? "bg-surface text-ink-primary border border-border-subtle"
                  : "text-ink-secondary hover:text-ink-primary"
              )}
            >
              {item.label}
            </button>
          );
        })}
      </div>
      {activeItem && (
        <div
          role="tabpanel"
          id={`panel-${activeItem.id}`}
          aria-labelledby={`tab-${activeItem.id}`}
        >
          {activeItem.content}
        </div>
      )}
    </div>
  );
}
