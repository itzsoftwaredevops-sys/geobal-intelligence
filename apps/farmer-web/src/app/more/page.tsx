"use client";

import React from "react";
import { useTranslation } from "@geobal/localization";
import {
  Badge,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  LanguageSwitcher,
  SimulatedBadge,
  ThemeToggle
} from "@geobal/ui";
import { FarmerShell } from "@/components/FarmerShell";
import { SIMULATED_SYNC_QUEUE } from "@/lib/demoData";

export default function FarmerMorePage() {
  const { t } = useTranslation();

  return (
    <FarmerShell pageTitle={t.nav.more} syncStatus="PENDING_UPLOAD" showSimulatedBanner>
      <div className="flex flex-col gap-4">
        <Card>
          <CardHeader>
            <CardTitle>Preferences</CardTitle>
            <CardDescription>Language and display theme are saved locally in your browser.</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <span className="text-sm font-medium text-ink-primary">{t.common.language}</span>
              <LanguageSwitcher id="more-locale-select" />
            </div>
            <ThemeToggle />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <CardTitle>Offline Sync Queue</CardTitle>
              <SimulatedBadge />
            </div>
            <CardDescription>
              IndexedDB persistence and Idempotency-Key background sync are implemented in Phase 13.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-2">
            {SIMULATED_SYNC_QUEUE.map((item) => (
              <div
                key={item.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-input border border-border-subtle p-3 text-sm"
              >
                <div>
                  <p className="font-medium text-ink-primary">{item.label}</p>
                  <p className="text-xs text-ink-secondary">{item.queuedAt}</p>
                </div>
                <Badge variant="warning">{t.sync.pendingUpload}</Badge>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </FarmerShell>
  );
}
