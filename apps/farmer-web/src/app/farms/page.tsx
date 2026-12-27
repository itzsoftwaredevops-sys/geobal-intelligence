"use client";

import React, { useEffect, useState } from "react";
import { Plus } from "lucide-react";
import { useTranslation } from "@geobal/localization";
import { GeobalApiError, type CropCode } from "@geobal/shared-types";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
  ErrorState,
  Input,
  LoadingSkeleton,
  Modal,
  NdviDisclaimer,
  Select,
  SimulatedBadge
} from "@geobal/ui";
import { FarmerShell } from "@/components/FarmerShell";
import { useOffline } from "@/components/OfflineProvider";
import { SIMULATED_FARMS, SIMULATED_FIELDS } from "@/lib/demoData";

interface LiveFarmItem {
  id: string;
  name: string;
  admin_region?: string;
  country_code?: string;
  total_area_ha?: number | null;
}

type LiveLoadState =
  | "preview"
  | "loading"
  | "ready"
  | "empty"
  | "unauthorized"
  | "unavailable";

export default function FarmerFarmsPage() {
  const { t } = useTranslation();
  const {
    localFields,
    queueFieldDraft,
    storageBackend,
    apiClient,
    isAuthenticated,
    sessionAccountId
  } = useOffline();
  const [modalOpen, setModalOpen] = useState(false);
  const [savedNotice, setSavedNotice] = useState(false);
  const [fieldName, setFieldName] = useState("");
  const [crop, setCrop] = useState<CropCode>("maize");

  const [liveState, setLiveState] = useState<LiveLoadState>("preview");
  const [liveFarms, setLiveFarms] = useState<LiveFarmItem[]>([]);
  const [liveError, setLiveError] = useState<string | null>(null);

  useEffect(() => {
    if (!apiClient || !isAuthenticated) {
      setLiveState("preview");
      setLiveFarms([]);
      setLiveError(null);
      return;
    }
    const controller = new AbortController();
    setLiveState("loading");
    setLiveError(null);
    void apiClient
      .listFarms(1, 25, { signal: controller.signal })
      .then((res) => {
        const items = Array.isArray(res.data) ? (res.data as LiveFarmItem[]) : [];
        setLiveFarms(items);
        setLiveState(items.length === 0 ? "empty" : "ready");
      })
      .catch((err: unknown) => {
        if (err instanceof GeobalApiError && err.code === "REQUEST_ABORTED") return;
        if (err instanceof GeobalApiError && (err.status === 401 || err.status === 403)) {
          setLiveState("unauthorized");
          setLiveError("Unauthorized: please sign in again to access authorized farm records.");
          return;
        }
        setLiveState("unavailable");
        setLiveError(err instanceof Error ? err.message : "Service unavailable.");
      });
    return () => controller.abort();
  }, [apiClient, isAuthenticated, sessionAccountId]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!fieldName.trim()) return;
    await queueFieldDraft({ name: fieldName.trim(), crop });
    setSavedNotice(true);
    setModalOpen(false);
    setFieldName("");
  };

  return (
    <FarmerShell pageTitle={t.nav.farms} showSimulatedBanner={liveState === "preview"}>
      <div className="flex flex-col gap-4">
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-card border border-border-subtle bg-surface p-3.5">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="font-display text-base font-semibold text-ink-primary">
              Registered Farms &amp; Fields
            </h2>
            <Badge variant={liveState === "ready" ? "healthy" : "info"}>
              {liveState === "ready"
                ? "Actual authorized data"
                : liveState === "loading"
                  ? "Loading"
                  : liveState === "empty"
                    ? "No records"
                    : liveState === "unauthorized"
                      ? "Unauthorized"
                      : liveState === "unavailable"
                        ? "Service unavailable"
                        : "Preview only"}
            </Badge>
          </div>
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

        {liveState === "loading" && <LoadingSkeleton variant="card" />}

        {(liveState === "unauthorized" || liveState === "unavailable") && (
          <ErrorState message={liveError ?? "Unable to load authorized farm records."} />
        )}

        {liveState === "empty" && (
          <EmptyState
            title="No authorized farms yet"
            description="Your authenticated session returned zero farm records from /api/v1/farms/."
          />
        )}

        {liveState === "ready" &&
          liveFarms.map((farm) => (
            <Card key={farm.id}>
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <CardTitle>{farm.name}</CardTitle>
                  <Badge variant="healthy">Authorized API</Badge>
                </div>
                <CardDescription>
                  {farm.admin_region ?? "Region unspecified"} · {farm.country_code ?? "NG"}
                  {typeof farm.total_area_ha === "number" ? ` · ${farm.total_area_ha} ha` : ""}
                </CardDescription>
              </CardHeader>
            </Card>
          ))}

        {liveState === "preview" &&
          SIMULATED_FARMS.map((farm) => {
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
