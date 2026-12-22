"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  CloudSun,
  FileBarChart2,
  LayoutDashboard,
  MapPin
} from "lucide-react";
import { useTranslation } from "@geobal/localization";
import { AppShell, type NavLinkItem } from "@geobal/ui";

export function OperationsShell({
  pageTitle,
  showSimulatedBanner = true,
  headerActions,
  children
}: {
  pageTitle: string;
  showSimulatedBanner?: boolean;
  headerActions?: React.ReactNode;
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const { t } = useTranslation();

  const navItems: NavLinkItem[] = [
    { href: "/", label: t.nav.overview, icon: <LayoutDashboard className="h-4 w-4" />, active: pathname === "/" },
    { href: "/surveillance", label: t.nav.surveillance, icon: <Activity className="h-4 w-4" />, active: pathname.startsWith("/surveillance") },
    { href: "/farms", label: t.nav.farms, icon: <MapPin className="h-4 w-4" />, active: pathname.startsWith("/farms") },
    { href: "/monitoring", label: t.nav.monitoring, icon: <CloudSun className="h-4 w-4" />, active: pathname.startsWith("/monitoring") },
    { href: "/reports", label: t.nav.reports, icon: <FileBarChart2 className="h-4 w-4" />, active: pathname.startsWith("/reports") }
  ];

  return (
    <AppShell
      appName={t.brand.operationsApp}
      pageTitle={pageTitle}
      scopeLabel="Tenant Scope: Organization RBAC (enforced in Phase 3 backend)"
      navItems={navItems}
      headerActions={headerActions}
      showSimulatedBanner={showSimulatedBanner}
      renderLink={(item, className, content, onClick) => (
        <Link
          href={item.href}
          className={className}
          aria-current={item.active ? "page" : undefined}
          onClick={onClick}
        >
          {content}
        </Link>
      )}
    >
      {children}
    </AppShell>
  );
}
