"use client";

import React, { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { api, FindingItem } from "@/lib/api";

export default function FindingDetailPage() {
  const params = useParams<{ id: string }>();
  const [finding, setFinding] = useState<FindingItem | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!params.id) return;
    api
      .getFinding(params.id)
      .then(setFinding)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load finding."))
      .finally(() => setLoading(false));
  }, [params.id]);

  if (loading) return <p className="text-sm text-slate-500">Loading finding details...</p>;
  if (error) return <p className="text-sm text-red-500">{error}</p>;
  if (!finding) return <p className="text-sm text-slate-500">Finding not found.</p>;

  return (
    <div className="space-y-6">
      <div>
        <span className="font-mono text-xs px-2 py-1 rounded bg-slate-100 dark:bg-slate-800">
          {finding.rule_id}
        </span>
        <h1 className="text-2xl font-bold mt-2">{finding.title}</h1>
        <p className="text-sm text-slate-500 mt-1">
          Severity: <strong>{finding.severity}</strong> &middot; Confidence:{" "}
          <strong>{finding.confidence}</strong> &middot; Status:{" "}
          <strong>{finding.status}</strong> &middot; Verification:{" "}
          <strong>{finding.verification_state}</strong>
        </p>
      </div>

      <section className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 space-y-2">
        <h2 className="font-semibold">Description</h2>
        <p className="text-sm text-slate-600 dark:text-slate-300">{finding.description}</p>
        <p className="text-xs font-mono text-slate-500">
          Endpoint: {finding.affected_method} {finding.affected_path}
        </p>
      </section>

      <section className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 space-y-2">
        <h2 className="font-semibold">Evidence</h2>
        {finding.evidence_items.length === 0 ? (
          <p className="text-sm text-slate-500">No evidence items recorded.</p>
        ) : (
          <ul className="space-y-2">
            {finding.evidence_items.map((ev) => (
              <li key={ev.id} className="text-sm border-l-2 border-emerald-500 pl-3">
                <p className="font-medium">{ev.summary}</p>
                {ev.location && <p className="text-xs font-mono text-slate-500">{ev.location}</p>}
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 space-y-2">
        <h2 className="font-semibold">Recommendation</h2>
        <p className="text-sm text-slate-600 dark:text-slate-300">{finding.recommendation}</p>
      </section>
    </div>
  );
}
