"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  ArrowDown,
  ArrowLeft,
  ArrowRight,
  ArrowUp,
  ArrowUpRight,
  Menu,
  RotateCcw,
  ShieldAlert,
  X
} from "lucide-react";
import {
  usePublicTranslation,
  type PublicTranslationDictionary
} from "@geobal/localization/public";
import { GeobalLogo } from "./GeobalLogo";
import { PublicLanguageSwitcher } from "./PublicLanguageSwitcher";
import { WorkspacePreviewCard } from "./WorkspacePreviews";

type DemoStageId = "field" | "review" | "region";
type WorkspaceId = "farmer" | "operations" | "command" | "research";
type DiscoverStageCopy = PublicTranslationDictionary["discover"]["stages"][DemoStageId];

const DEMO_STAGE_IDS: readonly DemoStageId[] = ["field", "review", "region"];
const WORKSPACE_IDS: readonly WorkspaceId[] = ["farmer", "operations", "command", "research"];

export interface DiscoverExperienceProps {
  /**
   * Optional operational launch link rendered only inside the Farmer tab panel.
   * Defaults to null (public demo safe default: zero operational navigation).
   */
  farmerWorkspaceLink?: React.ReactNode;
  /**
   * Optional action slot in the Science & Trust section.
   * Defaults to a safe in-page anchor back to #story.
   */
  scienceActionSlot?: React.ReactNode;
  /**
   * Optional operational link rendered in the footer alongside #top.
   * Defaults to null (public demo safe default: #top anchor only).
   */
  footerOperationalLink?: React.ReactNode;
}

function DemoIllustration({
  stage,
  copy,
  reviewLabels,
  regionLabels
}: {
  stage: DemoStageId;
  copy: DiscoverStageCopy;
  reviewLabels: {
    cardAria: string;
    tag: string;
    headline: string;
    model: string;
    cause: string;
    actionsHeading: string;
    confirm: string;
    morePhotos: string;
    reject: string;
  };
  regionLabels: {
    caption: string;
    check: string;
  };
}) {
  if (stage === "field") {
    return (
      <svg viewBox="0 0 420 260" className="h-auto w-full" role="img" aria-label={copy.svgAria}>
        <defs>
          <pattern id="demo-rows-a" width="10" height="10" patternUnits="userSpaceOnUse">
            <path d="M0 5H10" stroke="#B4E9C4" strokeOpacity="0.16" strokeWidth="1" />
          </pattern>
        </defs>
        <rect width="420" height="260" fill="#07211C" />
        <g transform="translate(210 130) rotate(-18) translate(-220 -150)">
          {[0, 1, 2, 3, 4].map((r) =>
            [0, 1, 2, 3, 4, 5, 6].map((c) => {
              const shade = ["#164137", "#1F5445", "#11332B", "#285F52"][(r * 3 + c * 5) % 4];
              const isFocus = r === 2 && c === 3;
              return (
                <g key={`${r}-${c}`}>
                  <rect
                    x={c * 62 + 8}
                    y={r * 58 + 8}
                    width="56"
                    height="52"
                    rx="3"
                    fill={isFocus ? "#2E6D51" : shade}
                    stroke={isFocus ? "#B4E9C4" : "#3F7363"}
                    strokeOpacity={isFocus ? 1 : 0.35}
                    strokeWidth={isFocus ? 2 : 1}
                  />
                  <rect x={c * 62 + 8} y={r * 58 + 8} width="56" height="52" fill="url(#demo-rows-a)" />
                </g>
              );
            })
          )}
          <circle cx="222" cy="150" r="16" fill="none" stroke="#B4E9C4" strokeWidth="1.5" strokeDasharray="3 3" />
          <circle cx="222" cy="150" r="5" fill="#F1F4EC" />
        </g>
        <rect x="0" y="0" width="420" height="260" fill="none" stroke="#B4E9C4" strokeOpacity="0.18" />
        <text x="16" y="242" fill="#B4E9C4" fontSize="10" fontFamily="ui-monospace, monospace" fontWeight="600">
          SYN-MZ-014
        </text>
      </svg>
    );
  }

  if (stage === "review") {
    return (
      <div
        data-review-card="true"
        role="region"
        aria-label={reviewLabels.cardAria}
        className="w-full border-b border-[#CFEADB]/15 bg-[#07211C] p-4 sm:p-6"
      >
        <div className="rounded-[8px] border border-[#396859] bg-[#0C2E27] p-4 sm:p-5">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-start">
            <div className="flex h-[106px] w-full shrink-0 items-center justify-center rounded-[6px] border border-dashed border-[#518F66] bg-[#17483B] sm:w-[124px]">
              <svg viewBox="0 0 96 80" className="h-[74px] w-auto" aria-hidden="true">
                <path d="M48 8C30 28 28 54 48 72C68 54 66 28 48 8Z" fill="#518F66" fillOpacity="0.72" />
                <path d="M48 15V68" stroke="#051916" strokeWidth="2" />
                <line x1="36" y1="39" x2="60" y2="39" stroke="#B4E9C4" strokeWidth="2" strokeDasharray="3 2" />
              </svg>
            </div>
            <div className="min-w-0 flex-1">
              <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-[#B4E9C4]">
                {reviewLabels.tag}
              </p>
              <p className="mt-1.5 font-editorial text-xl leading-tight text-[#F1F4EC] sm:text-2xl">
                {reviewLabels.headline}
              </p>
              <div className="mt-2.5 border-t border-[#396859] pt-2.5">
                <p className="text-xs leading-relaxed text-[#B1C9BD] sm:text-[13px]">
                  {reviewLabels.model}
                </p>
                <p
                  data-review-cause="true"
                  className="mt-1.5 break-words text-xs font-semibold leading-relaxed text-[#F0C36D] sm:text-[13px]"
                >
                  {reviewLabels.cause}
                </p>
              </div>
            </div>
          </div>

          <div className="mt-4 rounded-[6px] border border-dashed border-[#4D8070] bg-[#07211C] px-3.5 py-2.5">
            <p className="text-[10px] font-semibold leading-snug text-[#A5C4B6] sm:text-[11px]">
              {reviewLabels.actionsHeading}
            </p>
            <p className="mt-1.5 break-words text-xs leading-relaxed text-[#E8F7E9]">
              {`1. ${reviewLabels.confirm} · 2. ${reviewLabels.morePhotos} · 3. ${reviewLabels.reject}`}
            </p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <svg viewBox="0 0 420 260" className="h-auto w-full" role="img" aria-label={copy.svgAria}>
      <rect width="420" height="260" fill="#07211C" />
      {[52, 104, 156, 208].map((y) => (
        <line key={`rh-${y}`} x1="0" y1={y} x2="420" y2={y} stroke="#285F64" strokeOpacity="0.4" strokeDasharray="4 4" />
      ))}
      {[70, 140, 210, 280, 350].map((x) => (
        <line key={`rv-${x}`} x1={x} y1="0" x2={x} y2="260" stroke="#285F64" strokeOpacity="0.4" strokeDasharray="4 4" />
      ))}
      <path d="M58 68L178 34L344 58L374 166L288 228L134 222L52 152Z" fill="#0E332B" stroke="#4D8070" strokeWidth="1.5" />
      {[
        { cx: 146, cy: 108, r: 24, color: "#B4E9C4", label: "n=18" },
        { cx: 232, cy: 142, r: 34, color: "#F0C36D", label: regionLabels.check },
        { cx: 304, cy: 98, r: 18, color: "#7FC5A1", label: "n=12" }
      ].map((cell) => (
        <g key={cell.label}>
          <circle cx={cell.cx} cy={cell.cy} r={cell.r} fill={cell.color} fillOpacity="0.22" stroke={cell.color} strokeWidth="2" />
          <circle cx={cell.cx} cy={cell.cy} r="4" fill={cell.color} />
          <text x={cell.cx} y={cell.cy + cell.r + 14} fill="#F1F4EC" fontSize="10" fontFamily="system-ui, sans-serif" textAnchor="middle">
            {cell.label}
          </text>
        </g>
      ))}
      <text x="16" y="244" fill="#B1C9BD" fontSize="9.5" fontFamily="system-ui, sans-serif">
        {regionLabels.caption}
      </text>
    </svg>
  );
}

export function DiscoverExperience({
  farmerWorkspaceLink = null,
  scienceActionSlot = null,
  footerOperationalLink = null
}: DiscoverExperienceProps) {
  const { t } = usePublicTranslation();
  const d = t.discover;
  const [stageIndex, setStageIndex] = useState(0);
  const [activeWorkspace, setActiveWorkspace] = useState<WorkspaceId>("farmer");
  const [menuOpen, setMenuOpen] = useState(false);
  const [scrollShift, setScrollShift] = useState(0);

  const heroRef = useRef<HTMLDivElement | null>(null);
  const menuBtnRef = useRef<HTMLButtonElement | null>(null);
  const stageRefs = useRef<Array<HTMLButtonElement | null>>([]);
  const tabRefs = useRef<Array<HTMLButtonElement | null>>([]);

  const stageId = DEMO_STAGE_IDS[stageIndex] ?? "field";
  const stageCopy = d.stages[stageId];
  const stageLabels: Record<DemoStageId, string> = {
    field: d.stageField,
    review: d.stageReview,
    region: d.stageRegion
  };

  const wsTitles: Record<WorkspaceId, string> = {
    farmer: t.brand.farmerApp,
    operations: t.brand.operationsApp,
    command: t.brand.commandApp,
    research: t.brand.researchApp
  };
  const ws = d.workspaces[activeWorkspace];

  const engineGroups = [
    {
      group: d.groupCapture,
      engines: [
        { name: "CropVision", ...d.engines.cropVision },
        { name: "PlantHealth", ...d.engines.plantHealth }
      ]
    },
    {
      group: d.groupEnvironment,
      engines: [
        { name: "AgroClimate", ...d.engines.agroClimate },
        { name: "GeoAgro", ...d.engines.geoAgro },
        { name: "PestRisk", ...d.engines.pestRisk },
        { name: "CropGrowth", ...d.engines.cropGrowth }
      ]
    },
    {
      group: d.groupGuidance,
      engines: [
        { name: "AgroAdvisor", ...d.engines.agroAdvisor },
        { name: "FoodSecurity", ...d.engines.foodSecurity }
      ]
    }
  ];

  useEffect(() => {
    if (!menuOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setMenuOpen(false);
        menuBtnRef.current?.focus();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [menuOpen]);

  useEffect(() => {
    const heroEl = heroRef.current;
    if (!heroEl || typeof window === "undefined" || typeof window.matchMedia !== "function") {
      return;
    }
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
    const desktop = window.matchMedia("(min-width: 1024px)");
    let inView = true;

    const update = () => {
      if (!inView || reduced.matches || !desktop.matches) {
        setScrollShift(0);
        return;
      }
      const progress = Math.min(1, Math.max(0, window.scrollY / Math.max(1, window.innerHeight)));
      setScrollShift(progress);
    };

    const observer =
      typeof IntersectionObserver !== "undefined"
        ? new IntersectionObserver(
            (entries) => {
              inView = Boolean(entries[0]?.isIntersecting ?? true);
              update();
            },
            { threshold: 0 }
          )
        : null;
    observer?.observe(heroEl);

    window.addEventListener("scroll", update, { passive: true });
    window.addEventListener("resize", update);
    reduced.addEventListener("change", update);
    update();
    return () => {
      observer?.disconnect();
      window.removeEventListener("scroll", update);
      window.removeEventListener("resize", update);
      reduced.removeEventListener("change", update);
    };
  }, []);

  const handleStageKeyDown = (e: React.KeyboardEvent<HTMLButtonElement>, idx: number) => {
    let nextIdx: number | null = null;
    if (e.key === "ArrowRight") nextIdx = (idx + 1) % DEMO_STAGE_IDS.length;
    else if (e.key === "ArrowLeft") nextIdx = (idx - 1 + DEMO_STAGE_IDS.length) % DEMO_STAGE_IDS.length;
    else if (e.key === "Home") nextIdx = 0;
    else if (e.key === "End") nextIdx = DEMO_STAGE_IDS.length - 1;
    if (nextIdx !== null) {
      e.preventDefault();
      setStageIndex(nextIdx);
      stageRefs.current[nextIdx]?.focus();
    }
  };

  const handleTabKeyDown = (e: React.KeyboardEvent<HTMLButtonElement>, idx: number) => {
    let nextIdx: number | null = null;
    if (e.key === "ArrowDown" || e.key === "ArrowRight") nextIdx = (idx + 1) % WORKSPACE_IDS.length;
    else if (e.key === "ArrowUp" || e.key === "ArrowLeft") nextIdx = (idx - 1 + WORKSPACE_IDS.length) % WORKSPACE_IDS.length;
    else if (e.key === "Home") nextIdx = 0;
    else if (e.key === "End") nextIdx = WORKSPACE_IDS.length - 1;
    if (nextIdx !== null) {
      e.preventDefault();
      const targetId = WORKSPACE_IDS[nextIdx];
      if (targetId) {
        setActiveWorkspace(targetId);
        tabRefs.current[nextIdx]?.focus();
      }
    }
  };

  const globeTransform =
    scrollShift > 0
      ? `translate3d(0, ${(scrollShift * 26).toFixed(1)}px, 0) scale(${(1 + scrollShift * 0.06).toFixed(3)})`
      : undefined;

  return (
    <div id="top" className="min-h-screen bg-[#051916] text-[#F1F4EC]">
      <a
        href="#discover-main"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-full focus:bg-[#B4E9C4] focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-[#051916]"
      >
        {t.common.skipToContent}
      </a>

      {/* Editorial Hero — Deep Canopy */}
      <div
        ref={heroRef}
        className="relative isolate flex flex-col overflow-hidden lg:min-h-[100svh]"
        style={{
          background:
            "radial-gradient(ellipse 68% 85% at 78% 56%, rgba(40, 95, 100, 0.42), transparent 65%), radial-gradient(ellipse 46% 36% at 0% 98%, rgba(19, 81, 69, 0.48), transparent 80%), linear-gradient(125deg, #082922 0%, #051916 52%, #041514 100%)"
        }}
      >
        {/* Subtle vertical editorial grid guides */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-y-0 left-[6vw] right-[6vw] -z-20 grid grid-cols-2 border-x border-[#B4E9C4]/[0.07] md:grid-cols-4"
        >
          <span className="border-r border-[#B4E9C4]/[0.06]" />
          <span className="hidden border-r border-[#B4E9C4]/[0.06] md:block" />
          <span className="hidden border-r border-[#B4E9C4]/[0.06] md:block" />
        </div>

        {/* Quiet topographical contour lines echoing the official Cover Banner */}
        <svg
          aria-hidden="true"
          viewBox="0 0 1440 320"
          preserveAspectRatio="none"
          className="pointer-events-none absolute bottom-0 left-0 right-0 -z-20 h-44 w-full opacity-25 sm:h-60"
        >
          {[0, 1, 2, 3, 4, 5, 6].map((i) => (
            <path
              key={i}
              d={`M-20 ${220 + i * 16} C 280 ${150 + i * 14}, 520 ${280 + i * 8}, 860 ${190 + i * 12} S 1260 ${245 + i * 10}, 1480 ${175 + i * 14}`}
              fill="none"
              stroke="#B4E9C4"
              strokeOpacity={i % 3 === 0 ? "0.28" : "0.14"}
              strokeWidth="1"
            />
          ))}
        </svg>

        {/* Compact Hairline Header */}
        <header className="relative flex min-h-[58px] items-center justify-between gap-2 border-b border-[#CFEADB]/20 px-4 py-2 sm:min-h-[70px] sm:gap-3 sm:px-[6vw] sm:py-2.5">
          <a href="#top" className="min-w-0 shrink-0 text-[#F1F4EC] hover:text-[#B4E9C4]">
            <GeobalLogo showWordmark variant="blend" size="sm" className="[&_span:last-child]:max-[359px]:tracking-[0.14em]" />
          </a>

          <nav aria-label={d.navPrimaryAria} className="hidden items-center gap-7 text-sm text-[#DCEBE3] lg:flex">
            <a href="#story" className="whitespace-nowrap transition-colors hover:text-[#B4E9C4]">
              {d.navHowItWorks}
            </a>
            <a href="#workspaces" className="whitespace-nowrap transition-colors hover:text-[#B4E9C4]">
              {d.navWorkspaces}
            </a>
            <a href="#science" className="whitespace-nowrap transition-colors hover:text-[#B4E9C4]">
              {d.navScience}
            </a>
          </nav>

          <div className="flex shrink-0 items-center gap-1.5 sm:gap-3">
            <div className="hidden sm:block [&_label]:sr-only [&_select]:border-[#CFEADB]/30 [&_select]:bg-[#082420] [&_select]:text-[#F1F4EC]">
              <PublicLanguageSwitcher id="discover-locale" />
            </div>
            <a
              href="#story"
              className="hidden min-h-[38px] shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full bg-[#E8F7E9] px-2.5 text-[11px] font-semibold text-[#051916] transition-colors hover:bg-[#B4E9C4] min-[375px]:inline-flex sm:min-h-[40px] sm:gap-2 sm:px-5 sm:text-sm"
            >
              <span>{d.navDemoCta}</span>
              <ArrowUpRight className="h-3.5 w-3.5 sm:h-4 sm:w-4" aria-hidden="true" />
            </a>
            <button
              ref={menuBtnRef}
              type="button"
              onClick={() => setMenuOpen((prev) => !prev)}
              aria-label={t.common.menu}
              aria-expanded={menuOpen}
              className="inline-flex min-h-[38px] min-w-[38px] shrink-0 items-center justify-center rounded-full border border-[#CFEADB]/30 text-[#F1F4EC] lg:hidden"
            >
              {menuOpen ? <X className="h-4 w-4" aria-hidden="true" /> : <Menu className="h-4 w-4" aria-hidden="true" />}
            </button>
          </div>
        </header>

        {/* Accessible Mobile & Tablet Navigation Menu */}
        {menuOpen && (
          <nav
            aria-label={d.navMobileAria}
            className="relative z-20 flex flex-col gap-1 border-b border-[#CFEADB]/20 bg-[#061F1B] px-4 py-4 sm:px-[6vw] lg:hidden"
          >
            <a
              href="#story"
              onClick={() => setMenuOpen(false)}
              className="flex min-h-[44px] items-center text-sm font-medium text-[#F1F4EC] hover:text-[#B4E9C4]"
            >
              {d.navHowItWorks}
            </a>
            <a
              href="#workspaces"
              onClick={() => setMenuOpen(false)}
              className="flex min-h-[44px] items-center text-sm font-medium text-[#F1F4EC] hover:text-[#B4E9C4]"
            >
              {d.navWorkspaces}
            </a>
            <a
              href="#science"
              onClick={() => setMenuOpen(false)}
              className="flex min-h-[44px] items-center text-sm font-medium text-[#F1F4EC] hover:text-[#B4E9C4]"
            >
              {d.navScience}
            </a>
            <a
              href="#story"
              onClick={() => setMenuOpen(false)}
              className="mt-1 inline-flex min-h-[44px] w-fit items-center gap-1.5 rounded-full bg-[#E8F7E9] px-4 text-sm font-semibold text-[#051916] hover:bg-[#B4E9C4] min-[375px]:hidden"
            >
              <span>{d.navDemoCta}</span>
              <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
            </a>
            <div className="pt-2 [&_label]:text-[#B1C9BD] [&_select]:border-[#CFEADB]/30 [&_select]:bg-[#082420] [&_select]:text-[#F1F4EC]">
              <PublicLanguageSwitcher id="discover-mobile-locale" />
            </div>
          </nav>
        )}

        {/* Main Hero Composition */}
        <div className="relative flex flex-1 flex-col gap-3 px-[5vw] py-4 sm:gap-5 sm:px-[6vw] sm:py-8 lg:grid lg:grid-cols-12 lg:items-center lg:gap-6 lg:py-8">
          <div className="relative z-10 lg:col-span-6">
            <div className="flex items-center gap-3 text-[10px] font-semibold uppercase tracking-[0.18em] text-[#B4E9C4] sm:text-[11px]">
              <span aria-hidden="true" className="h-px w-6 bg-current sm:w-8" />
              <span>{d.kicker}</span>
            </div>

            <h1
              className="mt-2.5 font-editorial font-normal tracking-[-0.035em] text-[#F1F4EC] sm:mt-4 lg:mt-5"
              style={{
                fontSize: "clamp(1.95rem, 4.85vw, 6.1rem)",
                lineHeight: 0.99
              }}
            >
              <span className="block">{d.headlineLine1}</span>
              <em className="mt-1 block font-normal italic text-[#B4E9C4]">
                {d.headlineLine2}
              </em>
            </h1>

            <p className="mt-2.5 max-w-[38ch] text-[13px] leading-snug text-[#C8DED3] sm:mt-4 sm:text-base sm:leading-relaxed lg:mt-5 lg:text-lg">
              {d.subtitle}
            </p>

            <div className="mt-3.5 flex flex-wrap items-center gap-x-4 gap-y-2 sm:mt-6 sm:gap-x-6 sm:gap-y-3 lg:mt-7">
              <a
                href="#story"
                className="inline-flex min-h-[44px] items-center gap-2 rounded-full bg-[#B4E9C4] px-4 text-[13px] font-semibold text-[#051916] transition-colors hover:bg-[#E8F7E9] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#F1F4EC] sm:min-h-[48px] sm:gap-2.5 sm:px-6 sm:text-sm"
              >
                <span>{d.primaryCta}</span>
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </a>
              <a
                href="#workspaces"
                className="inline-flex min-h-[44px] items-center gap-1.5 text-[13px] font-medium text-[#E8F7E9] transition-colors hover:text-[#B4E9C4] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#B4E9C4] sm:min-h-[48px] sm:gap-2 sm:text-sm"
              >
                <span>{d.secondaryCta}</span>
                <ArrowDown className="h-4 w-4" aria-hidden="true" />
              </a>
            </div>
          </div>

          <div className="relative mx-auto w-full max-w-[176px] sm:max-w-[420px] lg:col-span-6 lg:max-w-[min(46vw,70vh)]">
            <img
              src="/brand/field-globe-960.webp"
              srcSet="/brand/field-globe-640.webp 640w, /brand/field-globe-960.webp 960w"
              sizes="(max-width: 639px) 176px, (max-width: 1023px) 420px, 640px"
              width={960}
              height={960}
              alt={d.globeAlt}
              decoding="async"
              fetchPriority="high"
              className="pointer-events-none block h-auto w-full select-none mix-blend-screen"
              style={{
                transform: globeTransform,
                transition: "transform 120ms linear"
              }}
            />
          </div>
        </div>

        {/* Bottom Hairline Ribbon */}
        <div className="relative z-10 flex min-h-[54px] flex-wrap items-center justify-between gap-3 border-t border-[#CFEADB]/20 px-[6vw] py-3 text-[11px] font-semibold uppercase tracking-[0.14em] text-[#B1C9BD]">
          <a href="#story" className="inline-flex items-center gap-2 hover:text-[#B4E9C4]">
            <ArrowDown className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{d.ribbonLink}</span>
          </a>
          <span className="inline-flex items-center gap-2">
            <span aria-hidden="true" className="h-1.5 w-1.5 rounded-full bg-[#B4E9C4]" />
            <span>{d.ribbonBadge}</span>
          </span>
        </div>
      </div>

      <main id="discover-main">
        {/* Interactive Synthetic Field-to-Region Demo */}
        <section id="story" className="bg-[#F1F4EC] px-[6vw] py-16 text-[#10382F] md:py-24">
          <div className="grid grid-cols-1 items-start gap-10 lg:grid-cols-12 lg:gap-14">
            <div className="lg:col-span-5">
              <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#285F64]">
                {d.syntheticLabel} · {d.storyKicker}
              </p>
              <h2 className="mt-4 font-editorial text-4xl font-normal leading-[1.03] tracking-[-0.03em] sm:text-5xl">
                {d.storyTitle}
              </h2>
              <p className="mt-4 max-w-[44ch] text-base leading-relaxed text-[#455952]">
                {d.storyIntro}
              </p>
              <p className="mt-3 inline-flex items-center gap-2 rounded-full border border-[#B9C8BE] bg-white px-3 py-1 font-mono text-[11px] font-semibold text-[#10382F]">
                {d.caseBadge}
              </p>

              {/* Stage Switcher with keyboard arrows, Home, and End */}
              <div
                role="group"
                aria-label={d.stageGroupAria}
                className="mt-7 flex flex-wrap gap-6 border-b border-[#B9C8BE]"
              >
                {DEMO_STAGE_IDS.map((id, idx) => {
                  const active = idx === stageIndex;
                  return (
                    <button
                      key={id}
                      ref={(el) => {
                        stageRefs.current[idx] = el;
                      }}
                      type="button"
                      aria-pressed={active}
                      onClick={() => setStageIndex(idx)}
                      onKeyDown={(e) => handleStageKeyDown(e, idx)}
                      className={`min-h-[48px] border-b-[3px] px-1 text-sm transition-colors ${
                        active
                          ? "border-[#10382F] font-semibold text-[#10382F]"
                          : "border-transparent font-medium text-[#455952] hover:text-[#10382F]"
                      }`}
                    >
                      {stageLabels[id]}
                    </button>
                  );
                })}
              </div>

              {/* Step & Reset Controls */}
              <div className="mt-5 flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={() => setStageIndex((i) => Math.max(0, i - 1))}
                  disabled={stageIndex === 0}
                  className="inline-flex min-h-[40px] items-center gap-1.5 rounded-full border border-[#B9C8BE] bg-white px-4 text-sm font-medium text-[#10382F] transition-colors hover:border-[#10382F] disabled:cursor-not-allowed disabled:opacity-45"
                >
                  <ArrowLeft className="h-4 w-4" aria-hidden="true" />
                  {d.back}
                </button>
                <button
                  type="button"
                  onClick={() => setStageIndex((i) => Math.min(DEMO_STAGE_IDS.length - 1, i + 1))}
                  disabled={stageIndex === DEMO_STAGE_IDS.length - 1}
                  className="inline-flex min-h-[40px] items-center gap-1.5 rounded-full bg-[#10382F] px-4 text-sm font-semibold text-[#F1F4EC] transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-45"
                >
                  {d.next}
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </button>
                <button
                  type="button"
                  onClick={() => setStageIndex(0)}
                  className="inline-flex min-h-[40px] items-center gap-1.5 rounded-full px-3 text-sm font-medium text-[#455952] hover:text-[#10382F]"
                >
                  <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                  {d.reset}
                </button>
              </div>

              <div className="mt-6 flex items-start gap-2.5 border-l-2 border-[#835308] bg-[#E4EAE0] px-4 py-3 text-sm text-[#10382F]">
                <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[#835308]" aria-hidden="true" />
                <span>{d.safetyStatement}</span>
              </div>
            </div>

            <div className="lg:col-span-7">
              <div data-is-simulated="true" className="overflow-hidden rounded-[8px] bg-[#051916] text-[#F1F4EC]">
                <DemoIllustration
                  stage={stageId}
                  copy={stageCopy}
                  reviewLabels={{
                    cardAria: d.reviewCardAria,
                    tag: d.svgReviewTag,
                    headline: d.svgReviewHeadline,
                    model: d.svgReviewModel,
                    cause: d.svgReviewCause,
                    actionsHeading: d.svgReviewActionsHeading,
                    confirm: d.svgReviewConfirm,
                    morePhotos: d.svgReviewMorePhotos,
                    reject: d.svgReviewReject
                  }}
                  regionLabels={{
                    caption: d.svgRegionCaption,
                    check: d.svgRegionCheck
                  }}
                />
                <div aria-live="polite" className="p-6 sm:p-8">
                  <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-[#B4E9C4]">
                    {stageCopy.eyebrow}
                  </p>
                  <h3 className="mt-2 font-editorial text-3xl font-normal tracking-[-0.02em] sm:text-4xl">
                    {stageCopy.heading}
                  </h3>
                  <p className="mt-3 max-w-[54ch] text-sm leading-relaxed text-[#C8DED3] sm:text-base">
                    {stageCopy.body}
                  </p>
                  <p className="mt-4 rounded-[6px] border border-[#CFEADB]/15 bg-[#082420] px-3.5 py-2.5 text-xs text-[#E8F7E9]">
                    <strong className="font-semibold text-[#B4E9C4]">{d.whatChangesLabel}:</strong>{" "}
                    {stageCopy.whatChanges}
                  </p>
                  <div className="mt-5 flex flex-wrap items-center justify-between gap-2 border-t border-[#CFEADB]/15 pt-4 text-xs text-[#A5C4B6]">
                    <span>{stageCopy.meta}</span>
                    <span>{stageCopy.caption}</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Four Workspaces Switcher — Full WAI-ARIA Vertical Tabs */}
        <section id="workspaces" className="bg-[#051916] px-[6vw] py-16 text-[#F1F4EC] md:py-24">
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#B4E9C4]">
            {d.workspacesKicker}
          </p>
          <h2 className="mt-4 max-w-[16ch] font-editorial text-4xl font-normal leading-[1.02] tracking-[-0.03em] sm:text-6xl">
            {d.workspacesTitleLead}
            <em className="italic text-[#B4E9C4]">{d.workspacesTitleAccent}</em>
          </h2>

          <div className="mt-10 grid grid-cols-1 gap-8 lg:grid-cols-12 lg:gap-10">
            <div
              role="tablist"
              aria-orientation="vertical"
              aria-label={d.workspacesTablistAria}
              className="flex flex-col border-t border-[#CFEADB]/20 lg:col-span-5"
            >
              {WORKSPACE_IDS.map((id, idx) => {
                const item = d.workspaces[id];
                const active = id === activeWorkspace;
                return (
                  <button
                    key={id}
                    ref={(el) => {
                      tabRefs.current[idx] = el;
                    }}
                    id={`ws-tab-${id}`}
                    type="button"
                    role="tab"
                    tabIndex={active ? 0 : -1}
                    aria-selected={active}
                    aria-controls={`ws-panel-${id}`}
                    onClick={() => setActiveWorkspace(id)}
                    onKeyDown={(e) => handleTabKeyDown(e, idx)}
                    className={`flex min-h-[68px] items-center justify-between gap-4 border-b border-[#CFEADB]/20 px-2 py-4 text-left transition-colors ${
                      active ? "text-[#B4E9C4]" : "text-[#C8DED3] hover:text-[#F1F4EC]"
                    }`}
                  >
                    <span>
                      <span className="block font-editorial text-2xl font-normal sm:text-3xl">
                        {item.label}
                      </span>
                      <span className="mt-0.5 block text-xs text-[#A5C4B6]">
                        {item.audience}
                      </span>
                    </span>
                    <ArrowRight
                      className={`h-4 w-4 shrink-0 transition-opacity ${active ? "opacity-100" : "opacity-30"}`}
                      aria-hidden="true"
                    />
                  </button>
                );
              })}
            </div>

            <div
              id={`ws-panel-${activeWorkspace}`}
              role="tabpanel"
              aria-labelledby={`ws-tab-${activeWorkspace}`}
              tabIndex={0}
              className="flex flex-col justify-between rounded-[8px] border border-[#CFEADB]/20 bg-[#082420] p-6 sm:p-8 lg:col-span-7"
            >
              <div>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-[11px] font-semibold uppercase tracking-[0.16em] text-[#B4E9C4]">
                    {wsTitles[activeWorkspace]}
                  </span>
                  <span className="text-xs text-[#A5C4B6]">{ws.statusLabel}</span>
                </div>
                <p className="mt-5 max-w-[52ch] text-base leading-relaxed text-[#E2EFE8]">
                  {ws.description}
                </p>
                <ul className="mt-6 flex flex-col gap-2.5 border-t border-[#CFEADB]/15 pt-5 text-sm text-[#C8DED3]">
                  {[ws.h1, ws.h2, ws.h3].map((pt) => (
                    <li key={pt} className="flex items-start gap-2.5">
                      <span aria-hidden="true" className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-[#B4E9C4]" />
                      <span>{pt}</span>
                    </li>
                  ))}
                </ul>
                <WorkspacePreviewCard workspaceId={activeWorkspace} copy={d} />
              </div>

              <div className="mt-8 flex flex-wrap items-center gap-4">
                {activeWorkspace === "farmer" && farmerWorkspaceLink ? (
                  farmerWorkspaceLink
                ) : (
                  <span className="text-xs text-[#A5C4B6]">{d.standaloneNote}</span>
                )}
              </div>
            </div>
          </div>
        </section>

        {/* Eight Intelligence Engines — Honest Capability Ledger */}
        <section id="engines" className="bg-[#F1F4EC] px-[6vw] py-16 text-[#10382F] md:py-20">
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#285F64]">
            {d.enginesKicker}
          </p>
          <h2 className="mt-4 max-w-[20ch] font-editorial text-4xl font-normal leading-[1.04] tracking-[-0.03em] sm:text-5xl">
            {d.enginesTitle}
          </h2>
          <div className="mt-10 grid grid-cols-1 gap-8 md:grid-cols-3 md:gap-10">
            {engineGroups.map((group) => (
              <div key={group.group} className="flex flex-col border-t border-[#10382F]/25 pt-4">
                <h3 className="text-xs font-semibold uppercase tracking-[0.14em] text-[#285F64]">
                  {group.group}
                </h3>
                <dl className="mt-4 flex flex-col divide-y divide-[#C8D3C6]">
                  {group.engines.map((eng) => (
                    <div key={eng.name} className="py-4">
                      <div className="flex flex-wrap items-baseline justify-between gap-2">
                        <dt className="font-editorial text-xl text-[#10382F]">{eng.name}</dt>
                        <dd className="text-[11px] font-semibold uppercase tracking-[0.08em] text-[#455952]">
                          {eng.status}
                        </dd>
                      </div>
                      <dd className="mt-1 text-sm leading-relaxed text-[#455952]">{eng.note}</dd>
                    </div>
                  ))}
                </dl>
              </div>
            ))}
          </div>
        </section>

        {/* Science & Official Brand Editorial Panel */}
        <section id="science" className="bg-[#DCEBE1] px-[6vw] py-16 text-[#10382F] md:py-20">
          <div className="grid grid-cols-1 items-center gap-10 lg:grid-cols-12">
            <div className="lg:col-span-6">
              <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#285F64]">
                {d.scienceKicker}
              </p>
              <h2 className="mt-4 font-editorial text-4xl font-normal leading-[1.03] tracking-[-0.03em] sm:text-5xl">
                {d.scienceTitle}
              </h2>
              <p className="mt-5 max-w-[46ch] text-base leading-relaxed text-[#10382F]/85">
                {d.safetyStatement} {d.scienceBody}
              </p>
              <div className="mt-7 flex flex-wrap gap-3">
                {scienceActionSlot ?? (
                  <a
                    href="#story"
                    className="inline-flex min-h-[44px] items-center gap-2 rounded-full bg-[#10382F] px-5 text-sm font-semibold text-[#F1F4EC] hover:opacity-90"
                  >
                    <span>{d.primaryCta}</span>
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </a>
                )}
              </div>
            </div>

            <div className="lg:col-span-6">
              <figure className="overflow-hidden rounded-[8px] border border-[#10382F]/15 bg-[#051916]">
                <img
                  src="/brand/geobal-cover-banner.jpg"
                  alt={d.coverBannerAlt}
                  width={2048}
                  height={1152}
                  loading="lazy"
                  decoding="async"
                  className="block h-auto w-full object-cover"
                />
              </figure>
            </div>
          </div>
        </section>
        {/* Privacy & Demonstration Disclosure (B.3H Draft Notice) */}
        <section id="privacy" className="bg-[#F1F4EC] px-[6vw] py-14 text-[#10382F] md:py-16">
          <div className="grid grid-cols-1 gap-8 lg:grid-cols-12 lg:gap-12">
            <div className="lg:col-span-5">
              <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#285F64]">
                {d.privacyKicker}
              </p>
              <h2 className="mt-3 font-editorial text-3xl font-normal leading-[1.06] tracking-[-0.025em] sm:text-4xl">
                {d.privacyTitle}
              </h2>
              <p className="mt-3 max-w-[46ch] text-sm leading-relaxed text-[#455952] sm:text-base">
                {d.privacyBody}
              </p>
            </div>
            <div className="lg:col-span-7">
              <ul className="flex flex-col gap-3 border-t border-[#10382F]/20 pt-4 text-sm leading-relaxed text-[#10382F]">
                {[d.privacyP1, d.privacyP2, d.privacyP3, d.privacyP4].map((item) => (
                  <li key={item} className="flex items-start gap-2.5">
                    <span aria-hidden="true" className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-[#285F64]" />
                    <span>{item}</span>
                  </li>
                ))}
              </ul>
              <p className="mt-4 border-l-2 border-[#835308] bg-[#E4EAE0] px-4 py-3 text-xs leading-relaxed text-[#10382F]">
                {d.privacyHostNote}
              </p>
            </div>
          </div>
        </section>
      </main>

      {/* Compact Brand Footer */}
      <footer className="flex flex-col gap-6 border-t border-[#CFEADB]/15 bg-[#05100F] px-[6vw] py-8 text-sm text-[#B1C9BD] lg:flex-row lg:items-center lg:justify-between">
        <div className="flex items-center gap-4">
          <div className="shrink-0 rounded-xl bg-[radial-gradient(circle_at_center,rgba(180,233,196,0.22)_0%,rgba(40,95,100,0.18)_52%,transparent_78%)] p-2">
            <img
              src="/brand/geobal-logo.webp"
              alt={t.brand.name}
              width={1024}
              height={1024}
              loading="lazy"
              decoding="async"
              className="block h-14 w-14 object-contain mix-blend-screen sm:h-16 sm:w-16"
            />
          </div>
          <div>
            <p className="font-semibold text-[#F1F4EC]">{t.brand.name}</p>
            <p className="mt-1 max-w-[40ch] text-xs leading-relaxed">
              {d.footerNote}
            </p>
          </div>
        </div>

        <nav aria-label={d.footerNavAria} className="flex flex-wrap items-center gap-x-5 gap-y-1 text-xs font-medium text-[#DCEBE3]">
          <a
            href="#story"
            className="inline-flex min-h-[44px] items-center rounded-sm transition-colors hover:text-[#B4E9C4] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#B4E9C4]"
          >
            {d.navHowItWorks}
          </a>
          <a
            href="#workspaces"
            className="inline-flex min-h-[44px] items-center rounded-sm transition-colors hover:text-[#B4E9C4] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#B4E9C4]"
          >
            {d.navWorkspaces}
          </a>
          <a
            href="#engines"
            className="inline-flex min-h-[44px] items-center rounded-sm transition-colors hover:text-[#B4E9C4] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#B4E9C4]"
          >
            {d.navEngines}
          </a>
          <a
            href="#science"
            className="inline-flex min-h-[44px] items-center rounded-sm transition-colors hover:text-[#B4E9C4] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#B4E9C4]"
          >
            {d.navScience}
          </a>
          <a
            href="#privacy"
            className="inline-flex min-h-[44px] items-center rounded-sm transition-colors hover:text-[#B4E9C4] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#B4E9C4]"
          >
            {d.navPrivacy}
          </a>
          {footerOperationalLink}
          <a
            href="#top"
            className="inline-flex min-h-[44px] items-center gap-1.5 rounded-sm transition-colors hover:text-[#B4E9C4] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#B4E9C4]"
          >
            <span>{d.backToTop}</span>
            <ArrowUp className="h-3.5 w-3.5" aria-hidden="true" />
          </a>
        </nav>
      </footer>
    </div>
  );
}
