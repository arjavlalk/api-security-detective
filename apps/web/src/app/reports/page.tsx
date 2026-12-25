"use client";

import React, { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { api, ReportItem } from "@/lib/api";

function ReportsContent() {
  const params = useSearchParams();
  const paramAssessmentId = params.get("assessmentId");
  const [assessmentId, setAssessmentId] = useState<string | null>(paramAssessmentId);
  const [reports, setReports] = useState<ReportItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function load() {
      try {
        let targetId = paramAssessmentId;
        if (!targetId) {
          const list = await api.listAssessments();
          targetId = list.items[0]?.id ?? null;
        }
        setAssessmentId(targetId);
        if (targetId) {
          const res = await api.listReports(targetId);
          setReports(res.items);
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load reports.");
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [paramAssessmentId]);

  async function handleGenerate(format: "json" | "html") {
    if (!assessmentId) return;
    try {
      const created = await api.createReport(assessmentId, format);
      setReports((prev) => [created, ...prev]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate report.");
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-2xl font-bold">Reports</h1>
        {assessmentId && (
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => handleGenerate("json")}
              className="px-3 py-1.5 rounded-lg border border-lyra-400/60 dark:border-lyra-800 text-sm hover:bg-lyra-200/60 dark:hover:bg-lyra-800"
            >
              Generate JSON
            </button>
            <button
              type="button"
              onClick={() => handleGenerate("html")}
              className="px-3 py-1.5 rounded-lg bg-lyra-800 text-lyra-200 text-sm hover:bg-lyra-600 transition-colors"
            >
              Generate HTML
            </button>
          </div>
        )}
      </div>
      {loading && <p className="text-sm text-slate-500">Loading reports...</p>}
      {error && <p className="text-sm text-red-500">{error}</p>}
      {!loading && !error && reports.length === 0 && (
        <p className="text-sm text-slate-500">No reports generated yet.</p>
      )}
      <div className="space-y-3">
        {reports.map((r) => (
          <div
            key={r.id}
            className="p-4 rounded-xl border border-lyra-400/50 dark:border-lyra-800 bg-white/90 dark:bg-lyra-900"
          >
            <div className="flex items-center justify-between text-sm">
              <span className="font-semibold uppercase">{r.report_format} Report</span>
              <span className="text-xs text-lyra-600 dark:text-lyra-400">{r.created_at}</span>
            </div>
            <pre className="mt-2 p-3 rounded bg-lyra-200/50 dark:bg-lyra-950 text-xs overflow-x-auto max-h-48">
              {r.content.slice(0, 800)}
            </pre>
          </div>
        ))}
      </div>
    </div>
  );
}

export default function ReportsPage() {
  return (
    <Suspense fallback={<p className="text-sm text-slate-500">Loading...</p>}>
      <ReportsContent />
    </Suspense>
  );
}
