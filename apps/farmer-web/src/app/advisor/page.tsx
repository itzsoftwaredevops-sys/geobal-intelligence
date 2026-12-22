"use client";

import React, { useState } from "react";
import { ShieldCheck } from "lucide-react";
import { useTranslation } from "@geobal/localization";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Input
} from "@geobal/ui";
import { FarmerShell } from "@/components/FarmerShell";
import { OFFLINE_KNOWLEDGE_CARDS } from "@/lib/demoData";

export default function FarmerAdvisorPage() {
  const { t } = useTranslation();
  const [question, setQuestion] = useState("");
  const [submittedNotice, setSubmittedNotice] = useState(false);

  return (
    <FarmerShell pageTitle={t.nav.advisor} showSimulatedBanner={false}>
      <div className="flex flex-col gap-4">
        <Card className="border-status-info/40">
          <CardContent className="flex items-start gap-2.5 p-4 text-sm">
            <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-status-info" aria-hidden="true" />
            <p className="text-ink-primary">
              <strong>AgroAdvisor Safety Policy:</strong> Hybrid pipeline (validated rules → curated retrieval → model signals → explanation). LLMs never invent pesticide dosages or issue confirmed diagnoses.
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Ask a Question (Phase 11 Integration)</CardTitle>
            <CardDescription>
              Conversational advisory and multilingual voice support connect in Phase 11.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                setSubmittedNotice(true);
              }}
              className="flex flex-col gap-3"
            >
              <Input
                label="Describe what you observe in your field"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="Example: Yellowing lower leaves in maize after heavy rain"
              />
              <Button type="submit" size="touch">
                Preview Safety Check
              </Button>
              {submittedNotice && (
                <p role="status" className="text-xs text-ink-secondary">
                  No live LLM or dosage engine is enabled in Phase 1. Refer urgent symptoms to a qualified extension officer or agronomist.
                </p>
              )}
            </form>
          </CardContent>
        </Card>

        <div className="flex flex-col gap-3">
          <h2 className="font-display text-base font-semibold text-ink-primary">
            Offline Reference Library (Preview Draft)
          </h2>
          {OFFLINE_KNOWLEDGE_CARDS.map((card) => (
            <Card key={card.id}>
              <CardHeader>
                <div className="flex items-center justify-between gap-2">
                  <CardTitle className="text-base">{card.title}</CardTitle>
                  <Badge variant="info">{t.crops[card.crop]}</Badge>
                </div>
                <CardDescription>{card.source}</CardDescription>
              </CardHeader>
              <CardContent className="text-sm text-ink-primary">
                {card.summary}
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </FarmerShell>
  );
}
