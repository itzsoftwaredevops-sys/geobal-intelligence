"use client";

import React, { useState } from "react";
import { Plus } from "lucide-react";
import { useTranslation } from "@geobal/localization";
import type { CropCode } from "@geobal/shared-types";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Input,
  Modal,
  NdviDisclaimer,
  Select,
  SimulatedBadge
} from "@geobal/ui";
import { FarmerShell } from "@/components/FarmerShell";
import { useOffline } from "@/components/OfflineProvider";
import { SIMULATED_FARMS, SIMULATED_FIELDS } from "@/lib/demoData";

export default function FarmerFarmsPage() {
  const { t } = useTranslation();
  const { localFields, queueFieldDraft, storageBackend } = useOffline();
  const [modalOpen, setModalOpen] = useState(false);
  const [savedNotice, setSavedNotice] = useState(false);
  const [fieldName, setFieldName] = useState("");
  const [crop, setCrop] = useState<CropCode>("maize");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!fieldName.trim()) return;
    await queueFieldDraft({ name: fieldName.trim(), crop });
    setSavedNotice(true);
    setModalOpen(false);
    setFieldName("");
  };

  return (
    <FarmerShell pageTitle={t.nav.farms} showSimulatedBanner>
      <div className="flex flex-col gap-4">
        <div className="flex items-center justify-between gap-2">
          <h2 className="font-display text-lg font-semibold text-ink-primary">
            Registered Farms &amp; Fields
          </h2>
          <Button size="touch" onClick={() => setModalOpen(true)}>
            <Plus className="h-4 w-4" aria-hidden="true" />
            Add Field
          </Button>
        </div>

        {savedNotice && (
          <div
            role="status"
            className="rounded-card border border-status-info/40 bg-subtle px-4 py-3 text-sm text-ink-primary"
          >
            Field draft saved locally ({storageBackend}) and queued with an Idempotency-Key for sync.
          </div>
        )}

        {localFields.length > 0 && (
          <Card className="border-brand-primary/40">
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <CardTitle>Local Offline Drafts</CardTitle>
                <Badge variant="warning">{t.sync.pendingUpload}</Badge>
              </div>
              <CardDescription>
                Stored in local {storageBackend} storage until synced with /api/v1/fields/.
              </CardDescription>
            </CardHeader>
            <CardContent className="flex flex-col gap-2">
              {localFields.map((field) => (
                <div
                  key={field.id}
                  className="rounded-input border border-border-subtle bg-canvas p-3 text-sm"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-ink-primary">{field.name}</span>
                    <Badge variant="warning">{t.sync.pendingUpload}</Badge>
                  </div>
                  <p className="mt-1 text-xs text-ink-secondary">
                    {t.crops[field.crop]} · {field.stageLabel} · Saved {field.plantingDate}
                  </p>
                </div>
              ))}
            </CardContent>
          </Card>
        )}

        {SIMULATED_FARMS.map((farm) => {
          const fields = SIMULATED_FIELDS.filter((f) => f.farmId === farm.id);
          return (
            <Card key={farm.id}>
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <CardTitle>{farm.name}</CardTitle>
                  <div className="flex items-center gap-1.5">
                    <Badge variant={farm.syncStatus === "SYNCED" ? "healthy" : "warning"}>
                      {farm.syncStatus === "SYNCED" ? t.sync.synced : t.sync.pendingUpload}
                    </Badge>
                    <SimulatedBadge />
                  </div>
                </div>
                <CardDescription>
                  {farm.adminRegion} · {farm.totalAreaHa} ha · {farm.fieldCount} fields
                </CardDescription>
              </CardHeader>
              <CardContent className="flex flex-col gap-2">
                {fields.map((field) => (
                  <div
                    key={field.id}
                    className="rounded-input border border-border-subtle bg-canvas p-3 text-sm"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold text-ink-primary">{field.name}</span>
                      <Badge variant="info">{field.geometryType}</Badge>
                    </div>
                    <p className="mt-1 text-xs text-ink-secondary">
                      {t.crops[field.crop]} ({field.variety}) · {field.stageLabel} · Planted {field.plantingDate}
                    </p>
                    <p className="mt-1 text-xs text-ink-secondary tabular-nums">
                      NDVI:{" "}
                      {field.lastNdvi !== null
                        ? `${field.lastNdvi.toFixed(2)} (cloud ${field.cloudCoverPct ?? 0}%)`
                        : `Excluded (cloud cover ${field.cloudCoverPct ?? 0}%)`}
                    </p>
                  </div>
                ))}
              </CardContent>
            </Card>
          );
        })}

        <NdviDisclaimer />

        <Modal
          open={modalOpen}
          onClose={() => setModalOpen(false)}
          title="Register Field (Offline-First Draft)"
          description="Saves immediately to local IndexedDB and queues for idempotent sync."
        >
          <form onSubmit={(e) => void handleSubmit(e)} className="flex flex-col gap-4">
            <Input
              label="Field name"
              value={fieldName}
              onChange={(e) => setFieldName(e.target.value)}
              placeholder="e.g., North Terrace Plot"
              required
            />
            <Select
              label="Primary crop"
              value={crop}
              onChange={(e) => setCrop(e.target.value as CropCode)}
              options={[
                { value: "maize", label: t.crops.maize },
                { value: "rice", label: t.crops.rice },
                { value: "sorghum", label: t.crops.sorghum }
              ]}
            />
            <div className="flex justify-end gap-2">
              <Button variant="outline" onClick={() => setModalOpen(false)}>
                {t.common.cancel}
              </Button>
              <Button type="submit">{t.common.save}</Button>
            </div>
          </form>
        </Modal>
      </div>
    </FarmerShell>
  );
}
