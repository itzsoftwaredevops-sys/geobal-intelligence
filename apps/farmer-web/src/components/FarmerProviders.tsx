"use client";

import React from "react";
import { usePathname } from "next/navigation";
import { OfflineProvider } from "@/components/OfflineProvider";

/**
 * Isolates the public informational /discover route from private offline storage,
 * Service Worker registration, and session sync state owned by OfflineProvider.
 */
export function FarmerProviders({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const isPublicDiscover =
    pathname === "/discover" || pathname.startsWith("/discover/");

  if (isPublicDiscover) {
    return <>{children}</>;
  }

  return <OfflineProvider>{children}</OfflineProvider>;
}
