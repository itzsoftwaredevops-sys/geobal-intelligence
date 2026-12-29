"use client";

import React from "react";
import { ClipboardCheck, CircleDashed, Leaf, ShieldCheck } from "lucide-react";
import type { PublicTranslationDictionary } from "@geobal/localization/public";

export type PreviewWorkspaceId = "farmer" | "operations" | "command" | "research";

export function WorkspacePreviewCard({
  workspaceId,
  copy
}: {
  workspaceId: PreviewWorkspaceId;
  copy: PublicTranslationDictionary["discover"];
}) {
  if (workspaceId === "farmer") {
    return (
      <div
        data-workspace-preview="farmer"
        className="mt-6 overflow-hidden rounded-[6px] border border-[#CFEADB]/15 bg-[#051916] p-4"
      >
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2 text-[11px] font-semibold uppercase tracking-[0.12em] text-[#B4E9C4]">
          <span>{copy.previewBadge}</span>
          <span className="font-mono text-[#A5C4B6]">SYN-MZ-014</span>
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-[112px_1fr] sm:items-center">
          <div className="flex items-center justify-center rounded-[5px] border border-[#396859] bg-[#0C2E27] p-2">
            <svg viewBox="0 0 96 68" className="h-auto w-full max-w-[96px]" aria-hidden="true">
              <rect width="96" height="68" rx="4" fill="#07211C" />
              <path d="M48 10C34 24 32 44 48 58C64 44 62 24 48 10Z" fill="#2E6D51" stroke="#8EE0AE" strokeWidth="1.2" />
              <path d="M48 15V55" stroke="#051916" strokeWidth="1.5" />
              <line x1="39" y1="30" x2="57" y2="30" stroke="#B4E9C4" strokeWidth="1.6" strokeDasharray="3 2" />
              <line x1="40" y1="39" x2="56" y2="39" stroke="#F0C36D" strokeWidth="1.4" strokeDasharray="2 2" />
            </svg>
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2 text-xs font-medium text-[#E8F7E9]">
              <Leaf className="h-3.5 w-3.5 shrink-0 text-[#B4E9C4]" aria-hidden="true" />
              <span className="font-mono">{copy.previewFarmerLine1}</span>
            </div>
            <p className="mt-1.5 text-xs leading-relaxed text-[#A5C4B6]">{copy.previewFarmerLine2}</p>
          </div>
        </div>
      </div>
    );
  }

  if (workspaceId === "operations") {
    return (
      <div
        data-workspace-preview="operations"
        className="mt-6 overflow-hidden rounded-[6px] border border-[#CFEADB]/15 bg-[#051916] p-4"
      >
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2 text-[11px] font-semibold uppercase tracking-[0.12em] text-[#B4E9C4]">
          <span>{copy.previewBadge}</span>
          <span className="text-[#F0C36D]">{copy.previewOperationsStatus}</span>
        </div>
        <div className="flex flex-col gap-2">
          <div className="flex items-start gap-3 rounded-[5px] border border-[#518F66]/60 bg-[#0C2E27] px-3 py-2.5">
            <ClipboardCheck className="mt-0.5 h-4 w-4 shrink-0 text-[#F0C36D]" aria-hidden="true" />
            <div className="min-w-0">
              <p className="font-mono text-xs text-[#F1F4EC]">{copy.previewOperationsLine1}</p>
              <p className="mt-1 text-xs leading-relaxed text-[#C8DED3]">{copy.previewOperationsLine2}</p>
            </div>
          </div>
          <div
            aria-hidden="true"
            className="flex items-center justify-between rounded-[5px] border border-[#CFEADB]/10 bg-[#07211C] px-3 py-2 opacity-60"
          >
            <span className="h-2 w-24 rounded-full bg-[#396859]" />
            <span className="h-2 w-14 rounded-full bg-[#285F52]" />
          </div>
        </div>
      </div>
    );
  }

  if (workspaceId === "command") {
    return (
      <div
        data-workspace-preview="command"
        className="mt-6 overflow-hidden rounded-[6px] border border-[#CFEADB]/15 bg-[#051916] p-4"
      >
        <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2 text-[11px] font-semibold uppercase tracking-[0.12em] text-[#A5C4B6]">
          <span>{copy.previewBadge}</span>
          <span>k ≥ 10</span>
        </div>
        <svg
          viewBox="0 0 420 156"
          className="h-auto w-full"
          role="img"
          aria-label={copy.previewCommandSvgAria}
        >
          <rect width="420" height="156" rx="4" fill="#07211C" />
          {/* Genuine zero cell */}
          <rect x="14" y="16" width="188" height="54" rx="5" fill="#0C2E27" stroke="#8EE0AE" strokeWidth="1.2" />
          <circle cx="34" cy="43" r="8" fill="#8EE0AE" fillOpacity="0.25" stroke="#8EE0AE" strokeWidth="1.5" />
          <text x="52" y="39" fill="#F1F4EC" fontSize="11.5" fontFamily="system-ui, sans-serif" fontWeight="600">
            {copy.previewCommandZero}
          </text>
          <text x="52" y="55" fill="#A5C4B6" fontSize="9.5" fontFamily="ui-monospace, monospace">
            A · k ≥ 10
          </text>

          {/* Cloud-excluded cell */}
          <rect x="218" y="16" width="188" height="54" rx="5" fill="#0C2E27" stroke="#F0C36D" strokeWidth="1.2" strokeDasharray="4 3" />
          <circle cx="238" cy="43" r="8" fill="none" stroke="#F0C36D" strokeWidth="1.5" strokeDasharray="2 2" />
          <text x="256" y="39" fill="#F1F4EC" fontSize="11.5" fontFamily="system-ui, sans-serif" fontWeight="600">
            {copy.previewCommandCloud}
          </text>
          <text x="256" y="55" fill="#F0C36D" fontSize="9.5" fontFamily="ui-monospace, monospace">
            B · &lt; 70% clear
          </text>

          {/* Missing observation cell */}
          <rect x="14" y="84" width="188" height="54" rx="5" fill="#0C2E27" stroke="#8BD0E0" strokeWidth="1.2" strokeDasharray="4 3" />
          <rect x="26" y="103" width="16" height="16" rx="2" fill="none" stroke="#8BD0E0" strokeWidth="1.5" />
          <text x="52" y="107" fill="#F1F4EC" fontSize="11.5" fontFamily="system-ui, sans-serif" fontWeight="600">
            {copy.previewCommandMissing}
          </text>
          <text x="52" y="123" fill="#8BD0E0" fontSize="9.5" fontFamily="ui-monospace, monospace">
            C · k ≥ 10
          </text>

          {/* Suppressed cell — strictly zero leaked raw values */}
          <rect x="218" y="84" width="188" height="54" rx="5" fill="#09211D" stroke="#A5C4B6" strokeWidth="1.2" strokeDasharray="3 3" />
          <circle cx="238" cy="111" r="8" fill="none" stroke="#A5C4B6" strokeWidth="1.5" strokeDasharray="2 2" />
          <text x="256" y="107" fill="#E2EFE8" fontSize="11.5" fontFamily="system-ui, sans-serif" fontWeight="600">
            {copy.previewCommandSuppressed}
          </text>
          <text x="256" y="123" fill="#A5C4B6" fontSize="9.5" fontFamily="ui-monospace, monospace">
            D · k &lt; 10
          </text>
        </svg>
        <ul className="mt-3 grid grid-cols-1 gap-1.5 text-[11px] text-[#C8DED3] sm:grid-cols-2">
          <li className="flex items-center gap-2">
            <span aria-hidden="true" className="h-2.5 w-2.5 shrink-0 rounded-full border border-[#8EE0AE] bg-[#8EE0AE]/30" />
            <span>{copy.previewCommandZero}</span>
          </li>
          <li className="flex items-center gap-2">
            <span aria-hidden="true" className="h-2.5 w-2.5 shrink-0 rounded-full border border-dashed border-[#F0C36D]" />
            <span>{copy.previewCommandCloud}</span>
          </li>
          <li className="flex items-center gap-2">
            <span aria-hidden="true" className="h-2.5 w-2.5 shrink-0 rounded-[2px] border border-[#8BD0E0]" />
            <span>{copy.previewCommandMissing}</span>
          </li>
          <li className="flex items-center gap-2">
            <span aria-hidden="true" className="h-2.5 w-2.5 shrink-0 rounded-full border border-dashed border-[#A5C4B6]" />
            <span>{copy.previewCommandSuppressed}</span>
          </li>
        </ul>
        <p className="mt-2.5 text-[11px] text-[#A5C4B6]">{copy.previewCommandCaption}</p>
      </div>
    );
  }

  return (
    <div
      data-workspace-preview="research"
      className="mt-6 overflow-hidden rounded-[6px] border border-[#CFEADB]/15 bg-[#051916] p-4"
    >
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2 text-[11px] font-semibold uppercase tracking-[0.12em] text-[#B4E9C4]">
        <span>{copy.previewBadge}</span>
        <span className="font-mono text-[#F0C36D]">NOT_TRAINED</span>
      </div>
      <ul className="flex flex-col gap-2 text-xs text-[#E8F7E9]">
        <li className="flex items-start gap-2.5 rounded-[5px] border border-[#CFEADB]/12 bg-[#07211C] px-3 py-2">
          <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#B4E9C4]" aria-hidden="true" />
          <span className="font-mono">{copy.previewResearchLine1}</span>
        </li>
        <li className="flex items-start gap-2.5 rounded-[5px] border border-dashed border-[#CFEADB]/20 bg-[#07211C] px-3 py-2 text-[#C8DED3]">
          <CircleDashed className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#F0C36D]" aria-hidden="true" />
          <span>{copy.previewResearchLine2}</span>
        </li>
      </ul>
    </div>
  );
}
