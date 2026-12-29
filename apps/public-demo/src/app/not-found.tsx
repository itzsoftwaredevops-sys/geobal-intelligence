"use client";

import React from "react";
import { ArrowLeft } from "lucide-react";
import { usePublicTranslation } from "@geobal/localization/public";
import { GeobalLogo } from "@geobal/ui/discover";

export default function NotFoundPage() {
  const { t } = usePublicTranslation();
  const d = t.discover;

  return (
    <div className="flex min-h-screen flex-col justify-between bg-[#051916] px-[6vw] py-10 text-[#F1F4EC]">
      <header className="flex items-center justify-between border-b border-[#CFEADB]/20 pb-5">
        <a href="/" className="text-[#F1F4EC] hover:text-[#B4E9C4]">
          <GeobalLogo showWordmark variant="blend" size="sm" />
        </a>
      </header>

      <main className="my-auto py-16">
        <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#B4E9C4]">
          {d.notFoundEyebrow}
        </p>
        <h1 className="mt-4 max-w-[18ch] font-editorial text-4xl font-normal leading-[1.04] tracking-[-0.03em] sm:text-5xl">
          {d.notFoundTitle}
        </h1>
        <p className="mt-4 max-w-[48ch] text-base leading-relaxed text-[#C8DED3]">
          {d.notFoundBody}
        </p>
        <div className="mt-8">
          <a
            href="/"
            className="inline-flex min-h-[44px] items-center gap-2 rounded-full bg-[#B4E9C4] px-5 text-sm font-semibold text-[#051916] transition-colors hover:bg-[#E8F7E9]"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>{d.notFoundHomeCta}</span>
          </a>
        </div>
      </main>

      <footer className="border-t border-[#CFEADB]/20 pt-5 text-xs text-[#B1C9BD]">
        {d.footerNote}
      </footer>
    </div>
  );
}
