"use client";

import React from "react";
import { Info } from "lucide-react";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  NdviTrendChart,
  SimulatedBadge
} from "@geobal/ui";
import { OperationsShell } from "@/components/OperationsShell";
import { SIMULATED_NDVI_SERIES } from "@/lib/demoData";

export default function OperationsMonitoringPage() {
  return (
    <OperationsShell pageTitle="Climate & Satellite Monitoring" showSimulatedBanner>
      <div className="flex flex-col gap-6">
        <div
          role="note"
          className="flex items-start gap-2.5 rounded-card border border-status-info/40 bg-subtle px-4 py-3 text-sm text-ink-primary"
        >
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-status-info" aria-hidden="true" />
          <p>
            <strong className="font-semibold">Live feeds inactive:</strong> External weather and
            satellite vegetation services are not connected yet (this is not a network outage). No
            live update timestamp is available; sample data is shown below for layout preview.
          </p>
        </div>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Card className="border-t-2 border-t-[#285F64]">
            <CardHeader className="flex-row items-center justify-between space-y-0">
              <div>
                <CardTitle>AgroClimate Weather</CardTitle>
                <CardDescription>Weather service (Inactive)</CardDescription>
              </div>
              <SimulatedBadge />
            </CardHeader>
            <CardContent className="flex flex-col gap-2 text-sm text-ink-secondary">
              <p>Tracks temperature, rainfall, humidity, heat stress, drought indicators, and soil moisture.</p>
              <p>When live feeds are connected, each reading shows its source, retrieval time, and freshness.</p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex-row items-center justify-between space-y-0">
              <div>
                <CardTitle>GeoAgro Satellite</CardTitle>
                <CardDescription>Satellite vegetation service (Inactive)</CardDescription>
              </div>
              <SimulatedBadge />
            </CardHeader>
            <CardContent className="flex flex-col gap-2 text-sm text-ink-secondary">
              <p>Excludes cloudy scenes below 70% clear pixels before reporting vegetation indices (NDVI, EVI, NDWI).</p>
              <p>Attribution: Contains modified Copernicus Sentinel data (when authorized live scenes are ingested).</p>
            </CardContent>
          </Card>
        </div>

        <NdviTrendChart
          title="Vegetation Index Series (Sample Data)"
          subtitle="Demonstrates cloud-masked scene exclusion alongside sample vegetation points"
          points={SIMULATED_NDVI_SERIES}
          isSimulated
        />
      </div>
    </OperationsShell>
  );
}
