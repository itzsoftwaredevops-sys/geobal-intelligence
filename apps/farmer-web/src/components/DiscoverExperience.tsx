"use client";

import React from "react";
import Link from "next/link";
import { ArrowUpRight } from "lucide-react";
import { useTranslation } from "@geobal/localization";
import { DiscoverExperience as SharedDiscoverExperience } from "@geobal/ui/discover";

/**
 * Compatibility wrapper preserving GEOBAL FARMER's operational links to "/"
 * while sharing the single presentation implementation with apps/public-demo.
 */
export function DiscoverExperience() {
  const { t } = useTranslation();
  const label = t.discover.openFarmerWorkspace;

  return (
    <SharedDiscoverExperience
      farmerWorkspaceLink={
        <Link
          href="/"
          className="inline-flex min-h-[44px] items-center gap-2 rounded-full bg-[#B4E9C4] px-5 text-sm font-semibold text-[#051916] hover:bg-[#E8F7E9]"
        >
          <span>{label}</span>
          <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
        </Link>
      }
      scienceActionSlot={
        <Link
          href="/"
          className="inline-flex min-h-[44px] items-center gap-2 rounded-full bg-[#10382F] px-5 text-sm font-semibold text-[#F1F4EC] hover:opacity-90"
        >
          <span>{label}</span>
          <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
        </Link>
      }
      footerOperationalLink={
        <Link href="/" className="hover:text-[#B4E9C4]">
          {label}
        </Link>
      }
    />
  );
}
