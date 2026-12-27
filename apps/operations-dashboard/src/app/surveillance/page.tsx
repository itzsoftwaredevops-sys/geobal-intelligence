"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import { ArrowLeft, CheckCircle2, HelpCircle, RefreshCw, XCircle } from "lucide-react";
import { useTranslation } from "@geobal/localization";
import {
  GeobalApiClient,
  GeobalApiError,
  InMemorySessionStore,
  resolveRuntimeApiBaseUrl,
  type ExpertReviewDecision
} from "@geobal/shared-types";
import {
  AiStatusBanner,
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Input,
  NdviDisclaimer,
  SimulatedBadge
} from "@geobal/ui";
import { OperationsShell } from "@/components/OperationsShell";
import { SIMULATED_OBSERVATIONS } from "@/lib/demoData";

export default function SurveillanceWorkbenchPage() {
  const { t } = useTranslation();
  const sessionRef = useRef(new InMemorySessionStore());
  const [apiBaseUrl, setApiBaseUrl] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState(SIMULATED_OBSERVATIONS[0]?.id ?? "");
  const [cropFilter, setCropFilter] = useState("all");
  const [severityFilter, setSeverityFilter] = useState("all");
  const [mobileDetailOpen, setMobileDetailOpen] = useState(false);
  const [submittingDecision, setSubmittingDecision] = useState(false);
  const [reviewNotes, setReviewNotes] = useState("");
  const [decisionLog, setDecisionLog] = useState<Record<string, ExpertReviewDecision>>({});
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [authEmail, setAuthEmail] = useState<string | null>(null);
  const [apiStatus, setApiStatus] = useState<string>("Preview only (signed out)");
  const [apiError, setApiError] = useState<string | null>(null);

  useEffect(() => {
    try {
      setApiBaseUrl(resolveRuntimeApiBaseUrl(process.env.NEXT_PUBLIC_API_URL));
    } catch {
      setApiBaseUrl(null);
    }
  }, []);

  const apiClient = useMemo(() => {
    if (!apiBaseUrl) return null;
    try {
      return new GeobalApiClient({
        baseUrl: apiBaseUrl,
        session: sessionRef.current,
        onSessionExpired: () => {
          setAuthEmail(null);
          setApiStatus("Unauthorized — session expired");
        }
      });
    } catch {
      return null;
    }
  }, [apiBaseUrl]);

  const filteredObservations = useMemo(
    () =>
      SIMULATED_OBSERVATIONS.filter((obs) => {
        if (cropFilter !== "all" && obs.crop !== cropFilter) return false;
        if (severityFilter !== "all" && obs.severity !== severityFilter) return false;
        return true;
      }),
    [cropFilter, severityFilter]
  );

  const activeObs =
    filteredObservations.find((o) => o.id === selectedId) ??
    filteredObservations[0] ??
    null;

  const handleSignIn = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!apiClient) return;
    setApiError(null);
    setApiStatus("Loading...");
    try {
      await apiClient.login({ email: email.trim(), password });
      setAuthEmail(email.trim());
      setPassword("");
      const queue = await apiClient.listReviewQueue(1, 25);
      const count = Array.isArray(queue.data) ? queue.data.length : 0;
      setApiStatus(
        count === 0
          ? "No records in authorized review queue"
          : `Authorized queue loaded (${count} record(s))`
      );
    } catch (err) {
      setAuthEmail(null);
      setApiStatus("Unauthorized or unavailable");
      setApiError(err instanceof Error ? err.message : "Authentication failed.");
    }
  };

  const recordDecision = async (decision: ExpertReviewDecision) => {
    if (!activeObs || submittingDecision) return;
    setSubmittingDecision(true);
    setApiError(null);
    try {
      if (apiClient && authEmail && sessionRef.current.isAuthenticated()) {
        try {
          await apiClient.reviewDiagnosis(activeObs.id, {
            decision,
            notes: reviewNotes.trim() || "Verified in operations workbench",
            confirmed_condition_code:
              decision === "CONFIRM" || decision === "RECLASSIFY" ? "maize_leaf_blight" : undefined
          });
          setApiStatus(`Persisted review decision: ${decision}`);
        } catch (err) {
          setApiError(
            err instanceof GeobalApiError ? err.message : "Unable to persist review decision."
          );
        }
      }
      setDecisionLog((prev) => ({ ...prev, [activeObs.id]: decision }));
    } finally {
      setSubmittingDecision(false);
    }
  };

  return (
    <OperationsShell pageTitle="Expert Verification Workbench" showSimulatedBanner={!authEmail}>
      <div className="flex flex-col gap-4">
        {/* Filter Bar + Case Count first so the actionable queue appears immediately */}
        <div className="flex flex-wrap items-end gap-3 rounded-card border border-border-subtle bg-surface p-3.5">
          <div className="flex flex-col gap-1">
            <label htmlFor="ops-crop-filter" className="text-xs font-semibold uppercase tracking-[0.08em] text-ink-secondary">
              Crop
            </label>
            <select
              id="ops-crop-filter"
              value={cropFilter}
              onChange={(e) => setCropFilter(e.target.value)}
              className="min-h-[38px] rounded-input border border-border-subtle bg-surface px-3 text-sm text-ink-primary"
            >
              <option value="all">All crops</option>
              <option value="maize">{t.crops.maize}</option>
              <option value="rice">{t.crops.rice}</option>
              <option value="sorghum">{t.crops.sorghum}</option>
            </select>
          </div>
          <div className="flex flex-col gap-1">
            <label htmlFor="ops-severity-filter" className="text-xs font-semibold uppercase tracking-[0.08em] text-ink-secondary">
              Severity
            </label>
            <select
              id="ops-severity-filter"
              value={severityFilter}
              onChange={(e) => setSeverityFilter(e.target.value)}
              className="min-h-[38px] rounded-input border border-border-subtle bg-surface px-3 text-sm text-ink-primary"
            >
              <option value="all">All severities</option>
              <option value="low">Low</option>
              <option value="moderate">Moderate</option>
              <option value="high">High</option>
            </select>
          </div>
          <div className="ml-auto flex flex-wrap items-center gap-2">
            <Badge variant={authEmail ? "healthy" : "info"}>{apiStatus}</Badge>
            <span className="text-xs font-medium text-ink-secondary tabular-nums">
              Showing {filteredObservations.length} of {SIMULATED_OBSERVATIONS.length} records
            </span>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Left Queue */}
          <section
            aria-label="Observation review queue"
            className={`flex flex-col gap-3 lg:col-span-4 ${mobileDetailOpen ? "hidden lg:flex" : "flex"}`}
          >
            {filteredObservations.length === 0 ? (
              <div className="rounded-card border border-dashed border-border-subtle bg-surface p-6 text-center text-sm text-ink-secondary">
                No observations match the selected filters.
              </div>
            ) : (
              filteredObservations.map((obs) => {
                const isSelected = obs.id === activeObs?.id;
                const localDecision = decisionLog[obs.id];
                return (
                  <button
                    key={obs.id}
                    type="button"
                    aria-pressed={isSelected}
                    onClick={() => {
                      setSelectedId(obs.id);
                      setMobileDetailOpen(true);
                    }}
                    className={`flex flex-col gap-1.5 rounded-card border p-4 text-left transition-colors ${
                      isSelected
                        ? "border-brand-primary border-l-4 bg-surface"
                        : "border-border-subtle bg-surface hover:bg-subtle"
                    }`}
                  >
                    <div className="flex w-full items-center justify-between gap-2">
                      <span className="font-semibold text-ink-primary">{obs.fieldName}</span>
                      <SimulatedBadge />
                    </div>
                    <span className="text-xs text-ink-secondary">
                      {t.crops[obs.crop]} · {obs.region} · Quality {Math.round(obs.imageQualityScore * 100)}%
                    </span>
                    <div className="flex flex-wrap items-center gap-1.5 pt-1">
                      <Badge variant={obs.severity === "high" ? "danger" : obs.severity === "moderate" ? "warning" : "healthy"}>
                        {obs.severity}
                      </Badge>
                      <Badge variant="info">{obs.diagnosisStatus}</Badge>
                      {localDecision && <Badge variant="healthy">Reviewed: {localDecision}</Badge>}
                    </div>
                  </button>
                );
              })
            )}
          </section>

          {/* Right Detail Pane */}
          {activeObs && (
            <section
              aria-label="Observation detail"
              className={`flex flex-col gap-4 lg:col-span-8 ${mobileDetailOpen ? "flex" : "flex"}`}
            >
              <div className="lg:hidden">
                <Button size="sm" variant="outline" onClick={() => setMobileDetailOpen(false)}>
                  <ArrowLeft className="h-4 w-4" aria-hidden="true" />
                  Back to filtered queue
                </Button>
              </div>
              <Card>
                <CardHeader>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <CardTitle>{activeObs.fieldName}</CardTitle>
                      <CardDescription>
                        {activeObs.farmName} · Submitted by {activeObs.submittedBy} · {activeObs.observedAt}
                      </CardDescription>
                    </div>
                    <SimulatedBadge />
                  </div>
                </CardHeader>
                <CardContent className="flex flex-col gap-4">
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                    <div className="rounded-input border border-border-subtle bg-canvas p-3 text-sm">
                      <span className="text-xs text-ink-secondary">Current Status</span>
                      <p className="mt-1 font-semibold text-ink-primary">{activeObs.diagnosisStatus}</p>
                      <p className="text-xs text-ink-secondary">Not expert-confirmed yet</p>
                    </div>
                    <div className="rounded-input border border-border-subtle bg-canvas p-3 text-sm">
                      <span className="text-xs text-ink-secondary">Image Quality</span>
                      <p className="mt-1 font-semibold tabular-nums text-ink-primary">
                        {Math.round(activeObs.imageQualityScore * 100)}%
                      </p>
                      <p className="text-xs text-ink-secondary">Image quality gate (Pillow)</p>
                    </div>
                    <div className="rounded-input border border-border-subtle bg-canvas p-3 text-sm">
                      <span className="text-xs text-ink-secondary">Last NDVI (SCL ≥ 70%)</span>
                      <p className="mt-1 font-semibold tabular-nums text-ink-primary">
                        {activeObs.linkedNdvi !== null ? activeObs.linkedNdvi.toFixed(2) : "Cloud-masked"}
                      </p>
                      <p className="text-xs text-ink-secondary">{activeObs.linkedWeatherSummary}</p>
                    </div>
                  </div>

                  <div>
                    <h4 className="text-sm font-semibold text-ink-primary">Reported Symptom Summary</h4>
                    <p className="mt-1 text-sm text-ink-secondary">{activeObs.symptomSummary}</p>
                  </div>

                  <AiStatusBanner
                    status={activeObs.cropVisionStatus}
                    confidencePct={activeObs.confidencePct}
                  />

                  <NdviDisclaimer />

                  <div className="flex flex-col gap-3 rounded-card border border-border-subtle bg-canvas p-4">
                    <h4 className="font-display text-base font-semibold text-ink-primary">
                      Agronomist Verification Decision ({authEmail ? "Authorized API" : "Local UI Preview"})
                    </h4>
                    <Input
                      label="Clinical / field review notes"
                      value={reviewNotes}
                      onChange={(e) => setReviewNotes(e.target.value)}
                      placeholder="Record verified observations or reasons for reclassification..."
                    />
                    <div className="flex flex-wrap gap-2">
                      <Button
                        variant="primary"
                        size="sm"
                        disabled={submittingDecision}
                        onClick={() => void recordDecision("CONFIRM")}
                      >
                        <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                        Confirm
                      </Button>
                      <Button
                        variant="secondary"
                        size="sm"
                        disabled={submittingDecision}
                        onClick={() => void recordDecision("RECLASSIFY")}
                      >
                        <RefreshCw className="h-4 w-4" aria-hidden="true" />
                        Reclassify
                      </Button>
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={submittingDecision}
                        onClick={() => void recordDecision("NEEDS_MORE_DATA")}
                      >
                        <HelpCircle className="h-4 w-4" aria-hidden="true" />
                        Request More Photos
                      </Button>
                      <Button
                        variant="danger"
                        size="sm"
                        disabled={submittingDecision}
                        onClick={() => void recordDecision("REJECT")}
                      >
                        <XCircle className="h-4 w-4" aria-hidden="true" />
                        Reject
                      </Button>
                    </div>
                    {decisionLog[activeObs.id] && (
                      <p role="status" className="text-xs font-medium text-status-healthy">
                        Decision recorded: <strong>{decisionLog[activeObs.id]}</strong>.{" "}
                        {authEmail
                          ? "Submitted to the authorized review log."
                          : "Preview only — sign in below to save an official reviewer decision."}
                      </p>
                    )}
                  </div>
                </CardContent>
              </Card>
            </section>
          )}
        </div>

        {/* Accessible Reviewer Sign-In Panel (below active case so queue stays above the fold) */}
        <Card>
          <CardHeader className="pb-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <CardTitle className="text-base">Reviewer Sign-In</CardTitle>
              <Badge variant={authEmail ? "healthy" : "info"}>{apiStatus}</Badge>
            </div>
            <CardDescription>
              Sign in as an authorized agronomist to record official review decisions. While signed
              out, selections remain local UI previews only.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-2">
            {!authEmail ? (
              <form
                onSubmit={(e) => void handleSignIn(e)}
                className="grid grid-cols-1 gap-3 sm:grid-cols-3 sm:items-end"
              >
                <Input
                  label="Reviewer email"
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                />
                <Input
                  label="Password"
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                />
                <Button type="submit" size="sm" disabled={!apiClient}>
                  Sign In
                </Button>
              </form>
            ) : (
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-ink-secondary">
                <span>
                  Authenticated reviewer: <strong className="text-ink-primary">{authEmail}</strong>
                </span>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    sessionRef.current.clear();
                    setAuthEmail(null);
                    setApiStatus("Preview only (signed out)");
                  }}
                >
                  Sign Out
                </Button>
              </div>
            )}
            {apiError && (
              <p role="alert" className="text-xs font-medium text-status-danger">
                {apiError}
              </p>
            )}
          </CardContent>
        </Card>
      </div>
    </OperationsShell>
  );
}
