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
        <Card className="border-t-2 border-t-[#10382F]">
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <CardTitle>Seasonal PlantHealth Summary</CardTitle>
              <SimulatedBadge />
            </div>
            <CardDescription id="report-export-note-1">
              CSV / PDF export requires an authenticated API session with server-side RBAC.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex items-center justify-between gap-3">
            <Badge variant="info">contains_simulated: true</Badge>
            <Button size="sm" variant="outline" disabled aria-describedby="report-export-note-1">
              <FileDown className="h-4 w-4" aria-hidden="true" />
              Export Unavailable (Sign In Required)
            </Button>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <CardTitle>Geospatial Field Bundle</CardTitle>
              <SimulatedBadge />
            </div>
            <CardDescription id="report-export-note-2">
              GeoJSON export guarded by RBAC, tenant isolation &amp; audit_logs.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex items-center justify-between gap-3">
            <Badge variant="info">k-anonymity checked</Badge>
            <Button size="sm" variant="outline" disabled aria-describedby="report-export-note-2">
              <FileDown className="h-4 w-4" aria-hidden="true" />
              Export Unavailable (Sign In Required)
            </Button>
          </CardContent>
        </Card>
      </div>
    </OperationsShell>
  );
}
