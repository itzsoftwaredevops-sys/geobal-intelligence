"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Camera, Home, MapPin, MessageSquareText, MoreHorizontal } from "lucide-react";
import { useTranslation } from "@geobal/localization";
import type { SyncStatus } from "@geobal/shared-types";
import { LanguageSwitcher, MobileTabShell, ThemeToggle, type MobileTabItem } from "@geobal/ui";
import { useOffline } from "@/components/OfflineProvider";

export function FarmerShell({
  pageTitle,
  syncStatus,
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
  const { overallSyncStatus } = useOffline();
  const effectiveSyncStatus = syncStatus ?? overallSyncStatus;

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
      syncStatus={effectiveSyncStatus}
      showSimulatedBanner={showSimulatedBanner}
      tabs={tabs}
      headerActions={
        <div className="flex items-center gap-1.5">
          <div className="[&_select]:max-w-[104px] [&_select]:px-2 [&_select]:text-xs sm:[&_select]:max-w-none sm:[&_select]:px-3 sm:[&_select]:text-sm">
            <LanguageSwitcher id="farmer-header-locale" />
          </div>
          <ThemeToggle />
        </div>
      }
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
