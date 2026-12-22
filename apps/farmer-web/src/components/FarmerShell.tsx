"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Camera, Home, MapPin, MessageSquareText, MoreHorizontal } from "lucide-react";
import { useTranslation } from "@geobal/localization";
import type { SyncStatus } from "@geobal/shared-types";
import { LanguageSwitcher, MobileTabShell, type MobileTabItem } from "@geobal/ui";

export function FarmerShell({
  pageTitle,
  syncStatus = "SYNCED",
  showSimulatedBanner = true,
  children
}: {
  pageTitle: string;
  syncStatus?: SyncStatus;
  showSimulatedBanner?: boolean;
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const { t } = useTranslation();

  const tabs: MobileTabItem[] = [
    { href: "/", label: t.nav.home, icon: <Home className="h-5 w-5" />, active: pathname === "/" },
    { href: "/farms", label: t.nav.farms, icon: <MapPin className="h-5 w-5" />, active: pathname.startsWith("/farms") },
    { href: "/scan", label: t.nav.scan, icon: <Camera className="h-5 w-5" />, active: pathname.startsWith("/scan"), elevated: true },
    { href: "/advisor", label: t.nav.advisor, icon: <MessageSquareText className="h-5 w-5" />, active: pathname.startsWith("/advisor") },
    { href: "/more", label: t.nav.more, icon: <MoreHorizontal className="h-5 w-5" />, active: pathname.startsWith("/more") }
  ];

  return (
    <MobileTabShell
      appName={t.brand.farmerApp}
      pageTitle={pageTitle}
      syncStatus={syncStatus}
      showSimulatedBanner={showSimulatedBanner}
      tabs={tabs}
      headerActions={<LanguageSwitcher id="farmer-header-locale" />}
      renderLink={(tab, className, content) => (
        <Link href={tab.href} className={className} aria-current={tab.active ? "page" : undefined}>
          {content}
        </Link>
      )}
    >
      {children}
    </MobileTabShell>
  );
}
