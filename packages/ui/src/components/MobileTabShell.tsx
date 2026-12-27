"use client";

import React from "react";
import { useTranslation } from "@geobal/localization";
import type { SyncStatus } from "@geobal/shared-types";
import { GeobalLogo } from "./GeobalLogo";
import { Badge, type BadgeVariant } from "./Badge";
import { SimulatedDataBanner } from "./SimulatedDataBanner";
import { cn } from "../utils/cn";

export interface MobileTabItem {
  href: string;
  label: string;
  icon: React.ReactNode;
  active?: boolean;
  elevated?: boolean;
}

const SYNC_VARIANT: Record<SyncStatus, BadgeVariant> = {
  SYNCED: "healthy",
  PENDING_UPLOAD: "warning",
  SYNC_FAILED: "danger",
  OFFLINE_CACHED: "warning"
};

export function MobileTabShell({
  appName,
  pageTitle,
  syncStatus = "SYNCED",
  showSimulatedBanner = false,
  tabs,
  renderLink,
  headerActions,
  children
}: {
  appName: string;
  pageTitle: string;
  syncStatus?: SyncStatus;
  showSimulatedBanner?: boolean;
  tabs: MobileTabItem[];
  renderLink?: (item: MobileTabItem, className: string, content: React.ReactNode) => React.ReactNode;
  headerActions?: React.ReactNode;
  children: React.ReactNode;
}) {
  const { t } = useTranslation();

  const syncLabel = {
    SYNCED: t.sync.synced,
    PENDING_UPLOAD: t.sync.pendingUpload,
    SYNC_FAILED: t.sync.syncFailed,
    OFFLINE_CACHED: t.sync.offlineCached
  }[syncStatus];

  const defaultRenderLink = (item: MobileTabItem, className: string, content: React.ReactNode) => (
    <a href={item.href} className={className} aria-current={item.active ? "page" : undefined}>
      {content}
    </a>
  );

  const linkRenderer = renderLink ?? defaultRenderLink;

  return (
    <div className="mx-auto flex min-h-screen w-full max-w-2xl flex-col bg-canvas text-ink-primary lg:max-w-6xl">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-input focus:bg-brand-primary focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-brand-primary-fg"
      >
        {t.common.skipToContent}
      </a>

      <header className="sticky top-0 z-30 flex flex-wrap items-center justify-between gap-2 border-b border-border-subtle bg-surface px-3 py-2 sm:px-4 lg:px-8">
        <div className="flex min-w-0 items-center gap-2.5">
          <GeobalLogo size="sm" />
          <div className="min-w-0">
            <p className="whitespace-nowrap text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-secondary">
              {appName}
            </p>
            <h1 className="font-display text-base font-semibold leading-tight text-ink-primary sm:text-lg">
              {pageTitle}
            </h1>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-1.5 sm:gap-2">
          <Badge variant={SYNC_VARIANT[syncStatus]}>{syncLabel}</Badge>
          {headerActions}
        </div>
      </header>

      {showSimulatedBanner && <SimulatedDataBanner />}

      <main id="main-content" className="flex-1 px-4 pb-24 pt-4 sm:px-6 lg:px-8 lg:pt-6">
        {children}
      </main>

      <nav
        aria-label={appName}
        className="fixed bottom-0 left-0 right-0 z-40 mx-auto max-w-2xl border-t border-border-subtle bg-surface px-2 pb-[env(safe-area-inset-bottom)] pt-1.5 lg:max-w-6xl lg:px-8"
      >
        <div className="grid grid-cols-5 items-end gap-1">
          {tabs.map((tab) => {
            const cls = cn(
              "flex min-h-[48px] min-w-[48px] flex-col items-center justify-center gap-1 rounded-input px-1 py-1.5 text-[11px] font-medium transition-colors",
              tab.elevated
                ? "bg-brand-primary text-brand-primary-fg shadow-sm"
                : tab.active
                  ? "border-t-2 border-brand-primary bg-subtle text-ink-primary font-semibold"
                  : "border-t-2 border-transparent text-ink-secondary hover:bg-subtle hover:text-ink-primary"
            );
            return (
              <React.Fragment key={tab.href}>
                {linkRenderer(
                  tab,
                  cls,
                  <>
                    <span aria-hidden="true">{tab.icon}</span>
                    <span className="truncate max-w-full">{tab.label}</span>
                  </>
                )}
              </React.Fragment>
            );
          })}
        </div>
      </nav>
    </div>
  );
}
