"use client";

import React, { useMemo, useState } from "react";
import { ShieldCheck } from "lucide-react";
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
  Select
} from "@geobal/ui";
import { FarmerShell } from "@/components/FarmerShell";
import { useOffline } from "@/components/OfflineProvider";

export default function FarmerAdvisorPage() {
  const { t, locale } = useTranslation();
  const { knowledgePack, queueAdvisorQuestion, refreshKnowledgePack, isEffectivelyOnline } =
    useOffline();
  const [question, setQuestion] = useState("");
  const [cropFilter, setCropFilter] = useState<CropCode>("maize");
  const [searchQuery, setSearchQuery] = useState("");
  const [submittedNotice, setSubmittedNotice] = useState(false);

  const filteredArticles = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return knowledgePack.articles.filter((art) => {
      if (!q) return true;
      const title = (art.title[locale] ?? art.title.en).toLowerCase();
      const summary = (art.summary[locale] ?? art.summary.en).toLowerCase();
      return (
        title.includes(q) ||
        summary.includes(q) ||
        art.category.toLowerCase().includes(q) ||
        art.applicableCrops.some((c) => c.includes(q))
      );
    });
  }, [knowledgePack.articles, locale, searchQuery]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!question.trim()) return;
    await queueAdvisorQuestion(question.trim(), cropFilter);
    setSubmittedNotice(true);
    setQuestion("");
  };

  return (
    <FarmerShell pageTitle={t.nav.advisor} showSimulatedBanner={false}>
      <div className="flex flex-col gap-4">
        <div className="rounded-card border-l-4 border-status-info bg-surface px-4 py-3 text-sm text-ink-primary ring-1 ring-border-subtle">
          <div className="flex items-start gap-2.5">
            <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-status-info" aria-hidden="true" />
            <p>
              <strong>AgroAdvisor Safety Policy:</strong> Hybrid pipeline (validated rules → curated
              retrieval → model signals → explanation). Unreviewed draft translations remain pending
              native agronomic approval; LLMs never invent pesticide dosages or confirmed diagnoses.
            </p>
          </div>
        </div>

        <Card>
          <CardHeader>
            <CardTitle>Ask a Question (Offline-Queued)</CardTitle>
            <CardDescription>
              {isEffectivelyOnline
                ? "Questions queue locally with an Idempotency-Key for safe submission to /api/v1/advisor."
                : "You are offline. Questions are saved locally and sync once connected."}
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={(e) => void handleSubmit(e)} className="flex flex-col gap-3">
              <Select
                label="Crop context"
                value={cropFilter}
                onChange={(e) => setCropFilter(e.target.value as CropCode)}
                options={[
                  { value: "maize", label: t.crops.maize },
                  { value: "rice", label: t.crops.rice },
                  { value: "sorghum", label: t.crops.sorghum }
                ]}
              />
              <Input
                label="Describe what you observe in your field"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="Example: Yellowing lower leaves in maize after heavy rain"
                required
              />
              <Button type="submit" size="touch">
                Queue Advisory Question
              </Button>
              {submittedNotice && (
                <p role="status" className="text-xs text-status-healthy">
                  Question queued locally. No automated pesticide dosage or confirmed diagnosis will
                  ever be generated without qualified agronomist review.
                </p>
              )}
            </form>
          </CardContent>
        </Card>

        <div className="flex flex-col gap-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="font-display text-base font-semibold text-ink-primary">
                Offline Knowledge Pack ({knowledgePack.packVersion})
              </h2>
              <p className="text-xs text-ink-secondary">
                Source: {knowledgePack.source} · Integrity: {knowledgePack.contentSha256.slice(0, 18)}
                …
              </p>
            </div>
            <Button
              size="sm"
              variant="outline"
              onClick={() => void refreshKnowledgePack(locale)}
            >
              Cache Locale ({locale.toUpperCase()})
            </Button>
          </div>

          <Input
            label="Search offline library"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search armyworm, rice, sorghum, NDVI, safety..."
          />

          {filteredArticles.map((art) => (
            <Card key={art.articleId}>
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <CardTitle className="text-base">{art.title[locale] ?? art.title.en}</CardTitle>
                  <div className="flex flex-wrap gap-1">
                    {art.applicableCrops.map((crop) => (
                      <Badge key={crop} variant="info">
                        {t.crops[crop]}
                      </Badge>
                    ))}
                  </div>
                </div>
                <CardDescription>
                  {art.citation} · {art.validationStatus}
                </CardDescription>
              </CardHeader>
              <CardContent className="flex flex-col gap-2 text-sm text-ink-primary">
                <p>{art.summary[locale] ?? art.summary.en}</p>
                <p className="text-xs text-ink-secondary">
                  Voice script: {art.voiceScript[locale] ?? art.voiceScript.en}
                </p>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </FarmerShell>
  );
}
