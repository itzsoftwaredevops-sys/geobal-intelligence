"use client";

import React from "react";
import { useTranslation } from "@geobal/localization";
import {
  Badge,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableHeaderCell
} from "@geobal/ui";
import { ResearchShell } from "../../components/ResearchShell";
import { DATASET_CANDIDATES } from "../../lib/registryData";

function formatLicenseStatus(
  status: string,
  labels: {
    licensePending: string;
    licenseNotCollected: string;
    licenseApproved: string;
    licenseUnknown: string;
  }
): string {
  switch (status) {
    case "PENDING_LICENSE_VERIFICATION_AND_APPROVAL":
      return labels.licensePending;
    case "NOT_YET_COLLECTED":
      return labels.licenseNotCollected;
    case "VERIFIED_APPROVED":
      return labels.licenseApproved;
    default:
      return labels.licenseUnknown;
  }
}

export default function ResearchDatasetsPage() {
  const { t } = useTranslation();

  return (
    <ResearchShell pageTitle={t.nav.datasets}>
      <div className="flex flex-col gap-6">
        <Card className="border-t-2 border-t-[#10382F]">
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <CardTitle>Anti-Leakage Split Policy</CardTitle>
              <Badge variant="warning">0 B Downloaded</Badge>
            </div>
          </CardHeader>
          <CardContent className="text-sm text-ink-secondary">
            Random image-level splits are strictly prohibited. All dataset versions must group splits by farm, plot, plant, collection session, or geographic region, preserving an immutable independent external test set.
          </CardContent>
        </Card>

        <div className="flex flex-col gap-3 md:hidden" aria-label="Dataset candidates list">
          {DATASET_CANDIDATES.map((ds) => (
            <Card key={`mob-${ds.id}`}>
              <CardContent className="flex flex-col gap-2 p-4 text-sm">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <p className="font-semibold text-ink-primary">{ds.name}</p>
                  <Badge
                    variant={ds.licenseStatus === "VERIFIED_APPROVED" ? "healthy" : "warning"}
                    data-license-status={ds.licenseStatus}
                    title={ds.licenseStatus}
                    className="whitespace-normal text-left leading-snug"
                  >
                    {formatLicenseStatus(ds.licenseStatus, t.research)}
                  </Badge>
                </div>
                <p className="text-xs text-ink-secondary">
                  {ds.cropsCovered} · {ds.captureType} · <span className="tabular-nums">{ds.downloadedBytes} B</span>
                </p>
                <p className="text-xs leading-relaxed text-ink-secondary">{ds.domainShiftNotes}</p>
              </CardContent>
            </Card>
          ))}
        </div>

        <div className="hidden md:block">
          <TableContainer ariaLabel="Dataset candidates comparison table">
            <TableHead>
              <tr>
                <TableHeaderCell>Dataset</TableHeaderCell>
                <TableHeaderCell>Crops</TableHeaderCell>
                <TableHeaderCell>Capture Type</TableHeaderCell>
                <TableHeaderCell>License Gate</TableHeaderCell>
                <TableHeaderCell>Downloaded</TableHeaderCell>
                <TableHeaderCell>Bias / Domain Shift Notes</TableHeaderCell>
              </tr>
            </TableHead>
            <TableBody>
              {DATASET_CANDIDATES.map((ds) => (
                <tr key={ds.id}>
                  <TableCell className="font-semibold">{ds.name}</TableCell>
                  <TableCell>{ds.cropsCovered}</TableCell>
                  <TableCell>{ds.captureType}</TableCell>
                  <TableCell>
                    <Badge
                      variant={ds.licenseStatus === "VERIFIED_APPROVED" ? "healthy" : "warning"}
                      data-license-status={ds.licenseStatus}
                      title={ds.licenseStatus}
                      className="whitespace-normal text-left leading-snug"
                    >
                      {formatLicenseStatus(ds.licenseStatus, t.research)}
                    </Badge>
                  </TableCell>
                  <TableCell className="tabular-nums">{ds.downloadedBytes} B</TableCell>
                  <TableCell className="max-w-xs text-xs text-ink-secondary">{ds.domainShiftNotes}</TableCell>
                </tr>
              ))}
            </TableBody>
          </TableContainer>
        </div>
      </div>
    </ResearchShell>
  );
}
