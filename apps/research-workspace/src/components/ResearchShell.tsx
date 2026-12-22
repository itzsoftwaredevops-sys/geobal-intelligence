"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { BarChart3, Cpu, Database } from "lucide-react";
import { useTranslation } from "@geobal/localization";
import { AppShell, type NavLinkItem } from "@geobal/ui";

export function ResearchShell({
  pageTitle,
  children
}: {
  pageTitle: string;
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const { t } = useTranslation();

  const navItems: NavLinkItem[] = [
    { href: "/", label: t.nav.models, icon: <Cpu className="h-4 w-4" />, active: pathname === "/" },
    { href: "/datasets", label: t.nav.datasets, icon: <Database className="h-4 w-4" />, active: pathname.startsWith("/datasets") },
    { href: "/evaluation", label: t.nav.evaluation, icon: <BarChart3 className="h-4 w-4" />, active: pathname.startsWith("/evaluation") }
  ];

  return (
    <AppShell
      appName={t.brand.researchApp}
      pageTitle={pageTitle}
      scopeLabel="Role Scope: RESEARCHER / GLOBAL_ADMIN (MFA required for promotion)"
      navItems={navItems}
      showSimulatedBanner={false}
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
