"use client";

import React, { useState } from "react";
import { useTranslation } from "@geobal/localization";
import {
  Badge,
  Select,
  SimulatedBadge,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableHeaderCell
} from "@geobal/ui";
import { OperationsShell } from "@/components/OperationsShell";
import { SIMULATED_REGISTRY_FIELDS } from "@/lib/demoData";

export default function OperationsFarmsPage() {
  const { t } = useTranslation();
  const [cropFilter, setCropFilter] = useState("all");

  const filtered =
    cropFilter === "all"
      ? SIMULATED_REGISTRY_FIELDS
      : SIMULATED_REGISTRY_FIELDS.filter((f) => f.crop === cropFilter);

  return (
    <OperationsShell pageTitle="Farm & Field Registry" showSimulatedBanner>
      <div className="flex flex-col gap-4">
        <div className="flex flex-wrap items-end justify-between gap-3 rounded-card border border-border-subtle bg-surface p-3.5">
          <div className="w-full max-w-xs">
            <Select
              label="Filter by crop"
              value={cropFilter}
              onChange={(e) => setCropFilter(e.target.value)}
              options={[
                { value: "all", label: "All crops" },
                { value: "maize", label: t.crops.maize },
                { value: "rice", label: t.crops.rice },
                { value: "sorghum", label: t.crops.sorghum }
              ]}
            />
          </div>
          <span className="text-xs font-medium text-ink-secondary tabular-nums">
            {filtered.length} field record(s) · Synthetic preview
          </span>
        </div>

        <TableContainer>
          <TableHead>
            <tr>
              <TableHeaderCell>Field</TableHeaderCell>
              <TableHeaderCell>Farm</TableHeaderCell>
              <TableHeaderCell>Crop</TableHeaderCell>
              <TableHeaderCell>Area (ha)</TableHeaderCell>
              <TableHeaderCell>Geometry</TableHeaderCell>
              <TableHeaderCell>NDVI / Cloud</TableHeaderCell>
              <TableHeaderCell>Data</TableHeaderCell>
            </tr>
          </TableHead>
          <TableBody>
            {filtered.map((field) => (
              <tr key={field.id}>
                <TableCell className="font-medium">{field.name}</TableCell>
                <TableCell>{field.farmName}</TableCell>
                <TableCell>{t.crops[field.crop]}</TableCell>
                <TableCell className="tabular-nums">{field.areaHa.toFixed(1)}</TableCell>
                <TableCell>
                  <Badge variant="info">{field.geometryType}</Badge>
                </TableCell>
                <TableCell className="tabular-nums">
                  {field.lastNdvi !== null ? field.lastNdvi.toFixed(2) : "Masked"} ({field.cloudCoverPct ?? 0}%)
                </TableCell>
                <TableCell>
                  <SimulatedBadge />
                </TableCell>
              </tr>
            ))}
          </TableBody>
        </TableContainer>
      </div>
    </OperationsShell>
  );
}
