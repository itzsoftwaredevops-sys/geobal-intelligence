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
        <OfflineStaleBanner lastUpdated="Live external Open-Meteo and Copernicus providers are not activated under zero-spend authorization; simulated preview series shown." />

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Card className="border-t-2 border-t-[#285F64]">
            <CardHeader className="flex-row items-center justify-between space-y-0">
              <div>
                <CardTitle>AgroClimate Provider</CardTitle>
                <CardDescription>Open-Meteo provider-neutral adapter (Inactive)</CardDescription>
              </div>
              <SimulatedBadge />
            </CardHeader>
            <CardContent className="flex flex-col gap-2 text-sm text-ink-secondary">
              <p>Contract metrics: temperature, rainfall, humidity, heat-risk, drought index, soil moisture.</p>
              <p>Responses carry provider attribution, retrieval timestamp, and explicit staleness flags.</p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex-row items-center justify-between space-y-0">
              <div>
                <CardTitle>GeoAgro EO Pipeline</CardTitle>
                <CardDescription>Copernicus Sentinel-2 L2A + FAO WaPOR adapter (Inactive)</CardDescription>
              </div>
              <SimulatedBadge />
            </CardHeader>
            <CardContent className="flex flex-col gap-2 text-sm text-ink-secondary">
              <p>Enforces SCL cloud masking and ≥ 70% valid pixel threshold before computing NDVI, EVI, or NDWI.</p>
              <p>Attribution: Contains modified Copernicus Sentinel data (when authorized live scenes are ingested).</p>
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
