"use client";

import React from "react";
import { FileDown } from "lucide-react";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  SimulatedBadge
} from "@geobal/ui";
import { OperationsShell } from "@/components/OperationsShell";

export default function OperationsReportsPage() {
  return (
    <OperationsShell pageTitle="Reports & Authorized Exports" showSimulatedBanner>
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <CardTitle>Seasonal PlantHealth Summary</CardTitle>
              <SimulatedBadge />
            </div>
            <CardDescription>CSV / PDF export pipeline connects in Phase 12.</CardDescription>
          </CardHeader>
          <CardContent className="flex items-center justify-between gap-3">
            <Badge variant="info">contains_simulated: true</Badge>
            <Button size="sm" variant="outline" disabled>
              <FileDown className="h-4 w-4" aria-hidden="true" />
              Export (Phase 12)
            </Button>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <CardTitle>Geospatial Field Bundle</CardTitle>
              <SimulatedBadge />
            </div>
            <CardDescription>GeoJSON export guarded by RBAC &amp; audit_logs.</CardDescription>
          </CardHeader>
          <CardContent className="flex items-center justify-between gap-3">
            <Badge variant="info">k-anonymity checked</Badge>
            <Button size="sm" variant="outline" disabled>
              <FileDown className="h-4 w-4" aria-hidden="true" />
              Export (Phase 12)
            </Button>
          </CardContent>
        </Card>
      </div>
    </OperationsShell>
  );
}
