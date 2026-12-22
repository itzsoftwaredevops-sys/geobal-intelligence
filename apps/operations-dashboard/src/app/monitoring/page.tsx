"use client";

import React from "react";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  NdviTrendChart,
  OfflineStaleBanner,
  SimulatedBadge
} from "@geobal/ui";
import { OperationsShell } from "@/components/OperationsShell";
import { SIMULATED_NDVI_SERIES } from "@/lib/demoData";

export default function OperationsMonitoringPage() {
  return (
    <OperationsShell pageTitle="Climate & Satellite Monitoring" showSimulatedBanner>
      <div className="flex flex-col gap-6">
        <OfflineStaleBanner lastUpdated="Not yet connected (Phase 7 Open-Meteo & Phase 8 Sentinel-2 adapters)" />

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader className="flex-row items-center justify-between space-y-0">
              <div>
                <CardTitle>AgroClimate Provider</CardTitle>
                <CardDescription>Open-Meteo default adapter (Phase 7)</CardDescription>
              </div>
              <SimulatedBadge />
            </CardHeader>
            <CardContent className="flex flex-col gap-2 text-sm text-ink-secondary">
              <p>Planned metrics: temperature, rainfall, humidity, heat-risk, drought index, soil moisture.</p>
              <p>All responses will carry provider attribution, retrieval timestamp, and explicit staleness flags.</p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex-row items-center justify-between space-y-0">
              <div>
                <CardTitle>GeoAgro EO Pipeline</CardTitle>
                <CardDescription>Copernicus Sentinel-2 L2A + FAO WaPOR (Phase 8)</CardDescription>
              </div>
              <SimulatedBadge />
            </CardHeader>
            <CardContent className="flex flex-col gap-2 text-sm text-ink-secondary">
              <p>Enforces SCL cloud masking and ≥ 70% valid pixel threshold before computing NDVI, EVI, or NDWI.</p>
              <p>Attribution: Contains modified Copernicus Sentinel data (when live scenes are ingested).</p>
            </CardContent>
          </Card>
        </div>

        <NdviTrendChart
          title="Vegetation Index Series (Simulated Preview)"
          subtitle="Demonstrates cloud-masked scene exclusion alongside valid Sentinel-2 points"
          points={SIMULATED_NDVI_SERIES}
          isSimulated
        />
      </div>
    </OperationsShell>
  );
}
