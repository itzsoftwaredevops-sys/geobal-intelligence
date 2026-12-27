"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { ArrowDown, ArrowLeft, ArrowRight, ArrowUp, ArrowUpRight, Menu, RotateCcw, ShieldAlert, X } from "lucide-react";
import { useTranslation } from "@geobal/localization";
import { GeobalLogo, LanguageSwitcher } from "@geobal/ui";

type DemoStageId = "field" | "review" | "region";
type WorkspaceId = "farmer" | "operations" | "command" | "research";

interface DemoStageCopy {
  id: DemoStageId;
  eyebrow: string;
  heading: string;
  body: string;
  meta: string;
  illustrationCaption: string;
}

const DEMO_STAGES: readonly DemoStageCopy[] = [
  {
    id: "field",
    eyebrow: "01 · Field observation · is_simulated = true",
    heading: "Saved locally on device",
    body: "A grower records pale streaks on a fictional maize leaf. The observation stays queued in this illustrative story with no upload, real GPS coordinate, or treatment advice.",
    meta: "Queue state: Local draft only · No network call",
    illustrationCaption: "Illustrative field plot grid (fictional layout)"
  },
  {
    id: "review",
    eyebrow: "02 · Expert review · is_simulated = true",
    heading: "Awaiting human adjudication",
    body: "After simulated sync, the queued record enters an agronomist review queue with field notes and image-quality context. Its cause remains unknown pending qualified review.",
    meta: "Assessment status: POSSIBLE_SYMPTOM · Human review required",
    illustrationCaption: "Illustrative review record dossier (not confirmed)"
  },
  {
    id: "region",
    eyebrow: "03 · Regional summary · is_simulated = true",
    heading: "A pattern worth checking",
    body: "Grouped, anonymized reports (k ≥ 10 distinct farms) highlight areas where field teams may inspect further. A cluster alone never confirms crop disease.",
    meta: "Aggregation: Coarse cell · Individual farms suppressed",
    illustrationCaption: "Illustrative spatial aggregate (not satellite evidence)"
  }
];

interface WorkspaceSpec {
  id: WorkspaceId;
  label: string;
  title: string;
  audience: string;
  description: string;
  highlights: readonly string[];
  statusLabel: string;
  href: string | null;
}

const WORKSPACES: readonly WorkspaceSpec[] = [
  {
    id: "farmer",
    label: "Farmer",
    title: "GEOBAL FARMER",
    audience: "Smallholder & commercial growers",
    description: "One-handed mobile PWA designed for bright sunlight and weak connectivity: capture crop photos, inspect pending sync, and browse offline guidance.",
    highlights: ["Local IndexedDB queue with Idempotency-Key", "Client-side compression & EXIF stripping", "Honest NOT_TRAINED scan gate"],
    statusLabel: "Synthetic preview · Offline-capable",
    href: "/"
  },
  {
    id: "operations",
    label: "Operations",
    title: "GEOBAL OPERATIONS",
    audience: "Agronomists, extension officers & co-ops",
    description: "Structured triage workbench pairing observation details, crop context, and explicit confirmation controls with role-based authorization checks.",
    highlights: ["Filtered list-and-detail review queue", "Exact Confirm vs historical review distinction", "Role-checked audit review persistence"],
    statusLabel: "Synthetic preview · Pilot blocked",
    href: null
  },
  {
    id: "command",
    label: "Command",
    title: "GEOBAL COMMAND",
    audience: "Food-security teams & institutions",
    description: "Map-first regional intelligence console exposing only aggregated, privacy-suppressed cells alongside legends, provenance, and accessible data tables.",
    highlights: ["k ≥ 10 farm anonymity suppression", "Observed / estimated / simulated separation", "Keyboard-accessible map & table toggle"],
    statusLabel: "Synthetic preview · Live tiles inactive",
    href: null
  },
  {
    id: "research",
    label: "Research",
    title: "GEOBAL RESEARCH",
    audience: "Agricultural & ML scientists",
    description: "Disciplined governance workspace for dataset licensing, anti-leakage split contracts, evaluation prerequisites, and model promotion gates.",
    highlights: ["Persistent NOT_TRAINED baseline", "Zero fabricated accuracy or curves", "Independent external evaluation gate"],
    statusLabel: "Scaffold · No models trained",
    href: null
  }
];

const ENGINE_GROUPS = [
  {
    group: "Capture & diagnosis",
    engines: [
      { name: "CropVision", status: "NOT_TRAINED", note: "Authenticated, isolated inference scaffold; zero production models trained." },
      { name: "PlantHealth", status: "Needs scientific validation", note: "Separates unconfirmed symptoms from expert-reviewed records." }
    ]
  },
  {
    group: "Environment & risk",
    engines: [
      { name: "AgroClimate", status: "External provider required", note: "Weather adapter with explicit staleness and outage handling." },
      { name: "GeoAgro", status: "External provider required", note: "Cloud-masked vegetation indices; never standalone disease confirmation." },
      { name: "PestRisk", status: "Heuristic only", note: "Rule-based environmental risk scoring pending NARS calibration." },
      { name: "CropGrowth", status: "Heuristic only", note: "Growth-stage timelines and anomaly flags with draft crop calendars." }
    ]
  },
  {
    group: "Guidance & regional view",
    engines: [
      { name: "AgroAdvisor", status: "Needs expert validation", note: "Offline 5-locale library with strict pesticide-safety guardrails." },
      { name: "FoodSecurity", status: "Heuristic only", note: "Composite regional indicators enforcing k ≥ 10 anonymity." }
    ]
  }
] as const;

function DemoIllustration({ stage }: { stage: DemoStageId }) {
  if (stage === "field") {
    return (
      <svg
        viewBox="0 0 420 260"
        className="h-auto w-full"
        role="img"
        aria-label="Illustrative fictional maize field grid showing a single local draft marker"
      >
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
      </svg>
    );
  }

  if (stage === "review") {
    return (
      <svg
        viewBox="0 0 420 260"
        className="h-auto w-full"
        role="img"
        aria-label="Illustrative observation review record showing unknown cause awaiting agronomist"
      >
        <rect width="420" height="260" fill="#07211C" />
        <rect x="28" y="28" width="364" height="204" rx="8" fill="#0C2E27" stroke="#396859" />
        <rect x="48" y="52" width="128" height="106" rx="6" fill="#17483B" stroke="#518F66" strokeDasharray="4 3" />
        <path d="M112 72C94 94 92 122 112 142C132 122 130 94 112 72Z" fill="#518F66" fillOpacity="0.7" />
        <path d="M112 80V138" stroke="#051916" strokeWidth="2" />
        <line x1="100" y1="106" x2="124" y2="106" stroke="#B4E9C4" strokeWidth="2" strokeDasharray="3 2" />
        <text x="196" y="68" fill="#B4E9C4" fontSize="11" fontFamily="system-ui, sans-serif" fontWeight="600" letterSpacing="1.4">
          SYNTHETIC RECORD · MAIZE
        </text>
        <text x="196" y="96" fill="#F1F4EC" fontSize="20" fontFamily="Georgia, serif">
          Pale leaf streaks
        </text>
        <line x1="196" y1="112" x2="368" y2="112" stroke="#396859" />
        <text x="196" y="134" fill="#B1C9BD" fontSize="12" fontFamily="system-ui, sans-serif">
          Model status: NOT_TRAINED
        </text>
        <text x="196" y="156" fill="#F0C36D" fontSize="12" fontFamily="system-ui, sans-serif" fontWeight="600">
          Cause: Unknown — review needed
        </text>
        <rect x="48" y="182" width="104" height="30" rx="15" fill="#B4E9C4" />
        <text x="100" y="201" fill="#051916" fontSize="11" fontFamily="system-ui, sans-serif" fontWeight="700" textAnchor="middle">
          Confirm
        </text>
        <rect x="162" y="182" width="104" height="30" rx="15" fill="none" stroke="#6E9E8C" />
        <text x="214" y="201" fill="#F1F4EC" fontSize="11" fontFamily="system-ui, sans-serif" textAnchor="middle">
          More photos
        </text>
        <rect x="276" y="182" width="92" height="30" rx="15" fill="none" stroke="#6E9E8C" />
        <text x="322" y="201" fill="#F1F4EC" fontSize="11" fontFamily="system-ui, sans-serif" textAnchor="middle">
          Reject
        </text>
      </svg>
    );
  }

  return (
    <svg
      viewBox="0 0 420 260"
      className="h-auto w-full"
      role="img"
      aria-label="Illustrative coarse aggregated regional grid showing privacy-suppressed cluster"
    >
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
        { cx: 232, cy: 142, r: 34, color: "#F0C36D", label: "Check (n=31)" },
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
      <text x="16" y="244" fill="#B1C9BD" fontSize="10" fontFamily="system-ui, sans-serif">
        Coarse illustrative grid (k ≥ 10) · Cluster alone cannot confirm disease
      </text>
    </svg>
  );
}

export function DiscoverExperience() {
  const { t } = useTranslation();
  const [stageIndex, setStageIndex] = useState(0);
  const [activeWorkspace, setActiveWorkspace] = useState<WorkspaceId>("farmer");
  const [menuOpen, setMenuOpen] = useState(false);
  const [scrollShift, setScrollShift] = useState(0);

  const heroRef = useRef<HTMLDivElement | null>(null);
  const menuBtnRef = useRef<HTMLButtonElement | null>(null);

  const stage = DEMO_STAGES[stageIndex] ?? DEMO_STAGES[0]!;
  const stageLabels: Record<DemoStageId, string> = {
    field: t.discover.stageField,
    review: t.discover.stageReview,
    region: t.discover.stageRegion
  };
  const workspace = WORKSPACES.find((w) => w.id === activeWorkspace) ?? WORKSPACES[0]!;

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
    const desktop = window.matchMedia("(min-width: 768px)");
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

  const globeTransform =
    scrollShift > 0
      ? `translate3d(0, ${(scrollShift * 28).toFixed(1)}px, 0) scale(${(1 + scrollShift * 0.08).toFixed(3)})`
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
        className="relative isolate flex min-h-[100svh] flex-col overflow-hidden"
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
        <header className="relative z-20 flex min-h-[74px] items-center justify-between gap-2 border-b border-[#CFEADB]/20 px-4 py-3 sm:px-[6vw] sm:gap-3">
          <a href="#top" className="min-w-0 shrink-0 text-[#F1F4EC] hover:text-[#B4E9C4]">
            <GeobalLogo showWordmark variant="blend" size="sm" className="[&_span:last-child]:max-[359px]:tracking-[0.14em]" />
          </a>

          <nav aria-label="Primary" className="hidden items-center gap-7 text-sm text-[#DCEBE3] lg:flex">
            <a href="#story" className="whitespace-nowrap transition-colors hover:text-[#B4E9C4]">
              {t.discover.navHowItWorks}
            </a>
            <a href="#workspaces" className="whitespace-nowrap transition-colors hover:text-[#B4E9C4]">
              {t.discover.navWorkspaces}
            </a>
            <a href="#science" className="whitespace-nowrap transition-colors hover:text-[#B4E9C4]">
              {t.discover.navScience}
            </a>
          </nav>

          <div className="flex shrink-0 items-center gap-1.5 sm:gap-3">
            <div className="hidden sm:block [&_label]:sr-only [&_select]:border-[#CFEADB]/30 [&_select]:bg-[#082420] [&_select]:text-[#F1F4EC]">
              <LanguageSwitcher id="discover-locale" />
            </div>
            <a
              href="#story"
              className="inline-flex min-h-[38px] shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full bg-[#E8F7E9] px-3 text-xs font-semibold text-[#051916] transition-colors hover:bg-[#B4E9C4] sm:min-h-[40px] sm:gap-2 sm:px-5 sm:text-sm"
            >
              <span>{t.discover.navDemoCta}</span>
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
            aria-label="Mobile"
            className="relative z-20 flex flex-col gap-1 border-b border-[#CFEADB]/20 bg-[#061F1B] px-4 py-4 sm:px-[6vw] lg:hidden"
          >
            <a
              href="#story"
              onClick={() => setMenuOpen(false)}
              className="flex min-h-[44px] items-center text-sm font-medium text-[#F1F4EC] hover:text-[#B4E9C4]"
            >
              {t.discover.navHowItWorks}
            </a>
            <a
              href="#workspaces"
              onClick={() => setMenuOpen(false)}
              className="flex min-h-[44px] items-center text-sm font-medium text-[#F1F4EC] hover:text-[#B4E9C4]"
            >
              {t.discover.navWorkspaces}
            </a>
            <a
              href="#science"
              onClick={() => setMenuOpen(false)}
              className="flex min-h-[44px] items-center text-sm font-medium text-[#F1F4EC] hover:text-[#B4E9C4]"
            >
              {t.discover.navScience}
            </a>
            <div className="pt-2 [&_label]:text-[#B1C9BD] [&_select]:border-[#CFEADB]/30 [&_select]:bg-[#082420] [&_select]:text-[#F1F4EC]">
              <LanguageSwitcher id="discover-mobile-locale" />
            </div>
          </nav>
        )}

        {/* Main Hero Composition */}
        <div className="relative flex flex-1 flex-col justify-center px-[6vw] py-10 md:grid md:grid-cols-12 md:items-center md:py-12">
          <div className="relative z-10 md:col-span-6 lg:col-span-5">
            <div className="flex items-center gap-3.5 text-[11px] font-semibold uppercase tracking-[0.18em] text-[#B4E9C4]">
              <span aria-hidden="true" className="h-px w-9 bg-current" />
              <span>{t.discover.kicker}</span>
            </div>

            <h1
              className="mt-6 font-editorial font-normal tracking-[-0.04em] text-[#F1F4EC]"
              style={{
                fontSize: "clamp(2.5rem, 6vw, 6.75rem)",
                lineHeight: 0.98
              }}
            >
              <span className="block">{t.discover.headlineLine1}</span>
              <em className="mt-1 block font-normal italic text-[#B4E9C4]">
                {t.discover.headlineLine2}
              </em>
            </h1>

            <p className="mt-6 max-w-[34ch] text-base leading-relaxed text-[#C8DED3] sm:text-lg">
              {t.discover.subtitle}
            </p>

            <div className="mt-8 flex flex-wrap items-center gap-x-7 gap-y-3">
              <a
                href="#story"
                className="inline-flex min-h-[48px] items-center gap-3 rounded-full bg-[#B4E9C4] px-6 text-sm font-semibold text-[#051916] transition-colors hover:bg-[#E8F7E9]"
              >
                <span>{t.discover.primaryCta}</span>
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </a>
              <a
                href="#workspaces"
                className="inline-flex min-h-[48px] items-center gap-2 text-sm font-medium text-[#E8F7E9] transition-colors hover:text-[#B4E9C4]"
              >
                <span>{t.discover.secondaryCta}</span>
                <ArrowDown className="h-4 w-4" aria-hidden="true" />
              </a>
            </div>
          </div>

          <div className="relative mx-auto mt-6 w-full max-w-[400px] sm:max-w-[460px] md:col-span-6 md:mt-0 md:max-w-[540px] lg:col-span-7 lg:max-w-[min(50vw,74vh)]">
            <img
              src="/brand/field-globe-960.webp"
              srcSet="/brand/field-globe-640.webp 640w, /brand/field-globe-960.webp 960w"
              sizes="(max-width: 767px) 92vw, (max-width: 1280px) 46vw, 680px"
              width={960}
              height={960}
              alt="Sculptural illustration of cultivated agricultural fields wrapped in a maize leaf"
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
        <div className="relative z-10 flex min-h-[60px] flex-wrap items-center justify-between gap-3 border-t border-[#CFEADB]/20 px-[6vw] py-3 text-[11px] font-semibold uppercase tracking-[0.14em] text-[#B1C9BD]">
          <a href="#story" className="inline-flex items-center gap-2 hover:text-[#B4E9C4]">
            <ArrowDown className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{t.discover.ribbonLink}</span>
          </a>
          <span className="inline-flex items-center gap-2">
            <span aria-hidden="true" className="h-1.5 w-1.5 rounded-full bg-[#B4E9C4]" />
            <span>{t.discover.ribbonBadge}</span>
          </span>
        </div>
      </div>

      <main id="discover-main">
        {/* Interactive Synthetic Field-to-Region Demo */}
        <section id="story" className="bg-[#F1F4EC] px-[6vw] py-20 text-[#10382F] md:py-28">
          <div className="grid grid-cols-1 items-start gap-12 lg:grid-cols-12 lg:gap-16">
            <div className="lg:col-span-5">
              <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#285F64]">
                {t.discover.syntheticLabel} · Interactive story
              </p>
              <h2 className="mt-4 font-editorial text-4xl font-normal leading-[1.03] tracking-[-0.03em] sm:text-5xl">
                One observation. Three views.
              </h2>
              <p className="mt-5 max-w-[44ch] text-base leading-relaxed text-[#455952]">
                Step through one fictional maize report from offline capture to expert review and
                coarse regional aggregation. No network request or queue write occurs here.
              </p>

              {/* Stage Switcher */}
              <div
                role="group"
                aria-label="Synthetic observation stage"
                className="mt-8 flex flex-wrap gap-6 border-b border-[#B9C8BE]"
              >
                {DEMO_STAGES.map((item, idx) => {
                  const active = idx === stageIndex;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      aria-pressed={active}
                      onClick={() => setStageIndex(idx)}
                      className={`min-h-[48px] border-b-[3px] px-1 text-sm transition-colors ${
                        active
                          ? "border-[#10382F] font-semibold text-[#10382F]"
                          : "border-transparent font-medium text-[#455952] hover:text-[#10382F]"
                      }`}
                    >
                      {stageLabels[item.id]}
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
                  {t.discover.back}
                </button>
                <button
                  type="button"
                  onClick={() => setStageIndex((i) => Math.min(DEMO_STAGES.length - 1, i + 1))}
                  disabled={stageIndex === DEMO_STAGES.length - 1}
                  className="inline-flex min-h-[40px] items-center gap-1.5 rounded-full bg-[#10382F] px-4 text-sm font-semibold text-[#F1F4EC] transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-45"
                >
                  {t.discover.next}
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </button>
                <button
                  type="button"
                  onClick={() => setStageIndex(0)}
                  className="inline-flex min-h-[40px] items-center gap-1.5 rounded-full px-3 text-sm font-medium text-[#455952] hover:text-[#10382F]"
                >
                  <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                  {t.discover.reset}
                </button>
              </div>

              <div className="mt-6 flex items-start gap-2.5 border-l-2 border-[#835308] bg-[#E4EAE0] px-4 py-3 text-sm text-[#10382F]">
                <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[#835308]" aria-hidden="true" />
                <span>{t.discover.safetyStatement}</span>
              </div>
            </div>

            <div className="lg:col-span-7">
              <div className="overflow-hidden rounded-[8px] bg-[#051916] text-[#F1F4EC]">
                <DemoIllustration stage={stage.id} />
                <div aria-live="polite" className="p-6 sm:p-8">
                  <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-[#B4E9C4]">
                    {stage.eyebrow}
                  </p>
                  <h3 className="mt-2 font-editorial text-3xl font-normal tracking-[-0.02em] sm:text-4xl">
                    {stage.heading}
                  </h3>
                  <p className="mt-3 max-w-[54ch] text-sm leading-relaxed text-[#C8DED3] sm:text-base">
                    {stage.body}
                  </p>
                  <div className="mt-5 flex flex-wrap items-center justify-between gap-2 border-t border-[#CFEADB]/15 pt-4 text-xs text-[#A5C4B6]">
                    <span>{stage.meta}</span>
                    <span>{stage.illustrationCaption}</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Four Workspaces Switcher */}
        <section id="workspaces" className="bg-[#051916] px-[6vw] py-20 text-[#F1F4EC] md:py-28">
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#B4E9C4]">
            Platform workspaces
          </p>
          <h2 className="mt-4 max-w-[16ch] font-editorial text-4xl font-normal leading-[1.02] tracking-[-0.03em] sm:text-6xl">
            A shared view of{" "}
            <em className="italic text-[#B4E9C4]">crop health.</em>
          </h2>

          <div className="mt-12 grid grid-cols-1 gap-10 lg:grid-cols-12">
            <div role="tablist" aria-label="GEOBAL workspaces" className="flex flex-col border-t border-[#CFEADB]/20 lg:col-span-5">
              {WORKSPACES.map((item) => {
                const active = item.id === activeWorkspace;
                return (
                  <button
                    key={item.id}
                    type="button"
                    role="tab"
                    aria-selected={active}
                    onClick={() => setActiveWorkspace(item.id)}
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
              role="tabpanel"
              aria-label={workspace.title}
              className="flex flex-col justify-between rounded-[8px] border border-[#CFEADB]/20 bg-[#082420] p-6 sm:p-8 lg:col-span-7"
            >
              <div>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-[11px] font-semibold uppercase tracking-[0.16em] text-[#B4E9C4]">
                    {workspace.title}
                  </span>
                  <span className="text-xs text-[#A5C4B6]">{workspace.statusLabel}</span>
                </div>
                <p className="mt-5 max-w-[52ch] text-base leading-relaxed text-[#E2EFE8]">
                  {workspace.description}
                </p>
                <ul className="mt-6 flex flex-col gap-2.5 border-t border-[#CFEADB]/15 pt-5 text-sm text-[#C8DED3]">
                  {workspace.highlights.map((pt) => (
                    <li key={pt} className="flex items-start gap-2.5">
                      <span aria-hidden="true" className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-[#B4E9C4]" />
                      <span>{pt}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="mt-8 flex flex-wrap items-center gap-4">
                {workspace.href ? (
                  <Link
                    href={workspace.href}
                    className="inline-flex min-h-[44px] items-center gap-2 rounded-full bg-[#B4E9C4] px-5 text-sm font-semibold text-[#051916] hover:bg-[#E8F7E9]"
                  >
                    <span>{t.discover.openFarmerWorkspace}</span>
                    <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
                  </Link>
                ) : (
                  <span className="text-xs text-[#A5C4B6]">
                    Standalone workspace app in this monorepo (synthetic preview; pilot authorization denied).
                  </span>
                )}
              </div>
            </div>
          </div>
        </section>

        {/* Eight Intelligence Engines — Honest Capability Ledger */}
        <section className="bg-[#F1F4EC] px-[6vw] py-20 text-[#10382F]">
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#285F64]">
            Eight intelligence engines
          </p>
          <h2 className="mt-4 max-w-[20ch] font-editorial text-4xl font-normal leading-[1.04] tracking-[-0.03em] sm:text-5xl">
            Honest status for every module.
          </h2>
          <div className="mt-12 grid grid-cols-1 gap-10 md:grid-cols-3">
            {ENGINE_GROUPS.map((group) => (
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
        <section id="science" className="bg-[#DCEBE1] px-[6vw] py-20 text-[#10382F]">
          <div className="grid grid-cols-1 items-center gap-10 lg:grid-cols-12">
            <div className="lg:col-span-6">
              <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#285F64]">
                Science &amp; trust
              </p>
              <h2 className="mt-4 font-editorial text-4xl font-normal leading-[1.03] tracking-[-0.03em] sm:text-5xl">
                Where human judgment matters.
              </h2>
              <p className="mt-5 max-w-[46ch] text-base leading-relaxed text-[#10382F]/85">
                {t.discover.safetyStatement} A symptom or a change in vegetation index can have
                multiple causes. This preview illustrates how evidence reaches a qualified reviewer
                without automated diagnoses or unverified treatment dosages.
              </p>
              <div className="mt-7 flex flex-wrap gap-3">
                <Link
                  href="/"
                  className="inline-flex min-h-[44px] items-center gap-2 rounded-full bg-[#10382F] px-5 text-sm font-semibold text-[#F1F4EC] hover:opacity-90"
                >
                  <span>{t.discover.openFarmerWorkspace}</span>
                  <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
                </Link>
              </div>
            </div>

            <div className="lg:col-span-6">
              <figure className="overflow-hidden rounded-[8px] border border-[#10382F]/15 bg-[#051916]">
                <img
                  src="/brand/geobal-cover-banner.jpg"
                  alt="GEOBAL INTELLIGENCE brand banner over subtle agricultural contour lines"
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
      </main>

      {/* Restrained Brand Footer */}
      <footer className="flex flex-wrap items-center justify-between gap-6 bg-[#05100F] px-[6vw] py-10 text-sm text-[#B1C9BD]">
        <div className="flex items-center gap-5">
          <img
            src="/brand/geobal-logo.webp"
            alt="GEOBAL INTELLIGENCE"
            width={1024}
            height={1024}
            loading="lazy"
            decoding="async"
            className="h-24 w-24 shrink-0 object-contain mix-blend-screen sm:h-28 sm:w-28"
          />
          <div>
            <p className="font-semibold text-[#F1F4EC]">GEOBAL INTELLIGENCE</p>
            <p className="mt-1 max-w-[34ch] text-xs leading-relaxed">
              Pre-release engineering checkpoint (0.1.0-alpha.1). CropVision NOT_TRAINED · Pilot
              blocked · Not deployed.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-6">
          <Link href="/" className="hover:text-[#B4E9C4]">
            {t.discover.openFarmerWorkspace}
          </Link>
          <a href="#top" className="inline-flex items-center gap-1.5 hover:text-[#B4E9C4]">
            <span>Back to top</span>
            <ArrowUp className="h-3.5 w-3.5" aria-hidden="true" />
          </a>
        </div>
      </footer>
    </div>
  );
}
