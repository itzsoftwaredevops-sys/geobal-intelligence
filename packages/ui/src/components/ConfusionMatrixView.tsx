import React from "react";
import { FlaskConical } from "lucide-react";
import type { ConfusionMatrixData } from "@geobal/shared-types";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "./Card";
import { EmptyState } from "./EmptyState";

export function ConfusionMatrixView({
  data
}: {
  data: ConfusionMatrixData | null;
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Confusion Matrix</CardTitle>
        <CardDescription>
          Independent validation counts (rows = actual agronomist label, columns = predicted class).
        </CardDescription>
      </CardHeader>
      <CardContent>
        {!data ? (
          <EmptyState
            icon={<FlaskConical className="h-6 w-6" aria-hidden="true" />}
            title="No evaluation runs recorded yet"
            description="CropVision models are currently NOT_TRAINED. Confusion matrices will populate only after leak-free independent test evaluations are completed in Phase 5."
          />
        ) : (
          <div className="w-full overflow-x-auto">
            <p className="mb-3 text-xs text-ink-secondary">
              {data.evalType} · Model {data.modelVersion} · n = {data.sampleCount}
            </p>
            <table className="w-full border-collapse text-center text-sm tabular-nums">
              <thead>
                <tr>
                  <th className="border border-border-subtle bg-subtle px-3 py-2 text-xs text-ink-secondary">
                    Actual \ Pred
                  </th>
                  {data.labels.map((label) => (
                    <th
                      key={label}
                      scope="col"
                      className="border border-border-subtle bg-subtle px-3 py-2 text-xs font-semibold text-ink-primary"
                    >
                      {label}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {data.labels.map((rowLabel, rIdx) => (
                  <tr key={rowLabel}>
                    <th
                      scope="row"
                      className="border border-border-subtle bg-subtle px-3 py-2 text-left text-xs font-semibold text-ink-primary"
                    >
                      {rowLabel}
                    </th>
                    {(data.matrix[rIdx] ?? []).map((val, cIdx) => (
                      <td
                        key={`${rowLabel}-${data.labels[cIdx] ?? cIdx}`}
                        className="border border-border-subtle px-3 py-2 text-ink-primary"
                      >
                        {val}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
