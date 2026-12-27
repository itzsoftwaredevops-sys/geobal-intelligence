"use client";

import React, { useEffect, useRef, useState } from "react";
import { Menu, PanelLeftClose, PanelLeftOpen, X } from "lucide-react";
import { useTranslation } from "@geobal/localization";
import { GeobalLogo } from "./GeobalLogo";
import { LanguageSwitcher } from "./LanguageSwitcher";
import { ThemeToggle } from "./ThemeToggle";
import { SimulatedDataBanner } from "./SimulatedDataBanner";
import { cn } from "../utils/cn";

export interface NavLinkItem {
  href: string;
  label: string;
  icon: React.ReactNode;
  active?: boolean;
}

export function AppShell({
  appName,
  pageTitle,
  scopeLabel,
  navItems,
  renderLink,
  headerActions,
  showSimulatedBanner = false,
  children
}: {
  appName: string;
  pageTitle: string;
  scopeLabel?: string;
  navItems: NavLinkItem[];
  renderLink?: (item: NavLinkItem, className: string, children: React.ReactNode, onClick?: () => void) => React.ReactNode;
  headerActions?: React.ReactNode;
  showSimulatedBanner?: boolean;
  children: React.ReactNode;
}) {
  const { t } = useTranslation();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const menuBtnRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    if (!mobileOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setMobileOpen(false);
        menuBtnRef.current?.focus();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [mobileOpen]);

  const closeMobileDrawer = () => {
    setMobileOpen(false);
    menuBtnRef.current?.focus();
  };

  const linkClass = (active?: boolean) =>
    cn(
      "flex min-h-[42px] items-center gap-3 rounded-input px-3 text-sm font-medium transition-colors",
      active
        ? "border-l-2 border-[#B4E9C4] bg-sidebar-border/80 text-sidebar-text"
        : "border-l-2 border-transparent text-sidebar-muted hover:bg-sidebar-border/50 hover:text-sidebar-text"
    );

  const defaultRenderLink = (
    item: NavLinkItem,
    className: string,
    content: React.ReactNode,
    onClick?: () => void
  ) => (
    <a href={item.href} className={className} aria-current={item.active ? "page" : undefined} onClick={onClick}>
      {content}
    </a>
  );

  const linkRenderer = renderLink ?? defaultRenderLink;

  return (
    <div className="flex min-h-screen bg-canvas text-ink-primary">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-input focus:bg-brand-primary focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-brand-primary-fg"
      >
        {t.common.skipToContent}
      </a>

      {/* Desktop Sidebar */}
      <aside
        className={cn(
          "hidden shrink-0 flex-col border-r border-sidebar-border bg-sidebar-bg text-sidebar-text transition-all lg:flex",
          collapsed ? "w-[72px]" : "w-64"
        )}
      >
        <div className="flex h-16 items-center justify-between border-b border-sidebar-border px-4">
          <GeobalLogo showWordmark={!collapsed} subtitle={appName} variant="blend" size="sm" />
          <button
            type="button"
            onClick={() => setCollapsed((prev) => !prev)}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="inline-flex min-h-[34px] min-w-[34px] items-center justify-center rounded-input text-sidebar-muted hover:bg-sidebar-border hover:text-sidebar-text"
          >
            {collapsed ? (
              <PanelLeftOpen className="h-4 w-4" aria-hidden="true" />
            ) : (
              <PanelLeftClose className="h-4 w-4" aria-hidden="true" />
            )}
          </button>
        </div>

        <nav aria-label={appName} className="flex flex-1 flex-col gap-1 p-3">
          {navItems.map((item) => (
            <React.Fragment key={item.href}>
              {linkRenderer(
                item,
                linkClass(item.active),
                <>
                  <span className="shrink-0" aria-hidden="true">
                    {item.icon}
                  </span>
                  {!collapsed && <span className="truncate">{item.label}</span>}
                </>
              )}
            </React.Fragment>
          ))}
        </nav>

        {!collapsed && scopeLabel && (
          <div className="border-t border-sidebar-border p-4 text-xs text-sidebar-muted">
            {scopeLabel}
          </div>
        )}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-black/60" aria-hidden="true" onClick={closeMobileDrawer} />
          <aside
            role="dialog"
            aria-modal="true"
            aria-label={appName}
            className="relative z-10 flex w-72 max-w-[85vw] flex-col border-r border-sidebar-border bg-sidebar-bg text-sidebar-text"
          >
            <div className="flex h-16 items-center justify-between border-b border-sidebar-border px-4">
              <GeobalLogo showWordmark subtitle={appName} variant="blend" size="sm" />
              <button
                type="button"
                onClick={closeMobileDrawer}
                aria-label={t.common.close}
                className="inline-flex min-h-[40px] min-w-[40px] items-center justify-center rounded-input text-sidebar-text hover:bg-sidebar-border"
              >
                <X className="h-5 w-5" aria-hidden="true" />
              </button>
            </div>
            <nav aria-label={appName} className="flex flex-1 flex-col gap-1 p-3">
              {navItems.map((item) => (
                <React.Fragment key={item.href}>
                  {linkRenderer(
                    item,
                    linkClass(item.active),
                    <>
                      <span className="shrink-0" aria-hidden="true">
                        {item.icon}
                      </span>
                      <span>{item.label}</span>
                    </>,
                    () => setMobileOpen(false)
                  )}
                </React.Fragment>
              ))}
            </nav>
          </aside>
        </div>
      )}

      {/* Main Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex min-h-16 flex-wrap items-center justify-between gap-2 border-b border-border-subtle bg-surface px-4 py-2 sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <button
              ref={menuBtnRef}
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label={t.common.menu}
              aria-expanded={mobileOpen}
              className="inline-flex min-h-[40px] min-w-[40px] items-center justify-center rounded-input border border-border-subtle bg-surface text-ink-primary lg:hidden"
            >
              <Menu className="h-5 w-5" aria-hidden="true" />
            </button>
            <div className="min-w-0">
              <h1 className="truncate font-display text-lg font-bold text-ink-primary sm:text-xl">
                {pageTitle}
              </h1>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {headerActions}
            <LanguageSwitcher id={`locale-${appName.toLowerCase().replace(/\s+/g, "-")}`} />
            <ThemeToggle />
          </div>
        </header>

        {showSimulatedBanner && <SimulatedDataBanner />}

        <main id="main-content" className="flex-1 p-4 sm:p-6">
          {children}
        </main>
      </div>
    </div>
  );
}
