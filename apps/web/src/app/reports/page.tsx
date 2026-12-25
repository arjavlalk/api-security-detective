"use client";

import React, { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { api, hasSessionToken, ReportItem } from "@/lib/api";

function ReportsContent() {
  const router = useRouter();
  const params = useSearchParams();
  const paramAssessmentId = params.get("assessmentId");
  const [assessmentId, setAssessmentId] = useState<string | null>(paramAssessmentId);
  const [reports, setReports] = useState<ReportItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!hasSessionToken()) {
      router.replace("/settings?next=/reports");
      return;
    }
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
  }, [paramAssessmentId, router]);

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
              className="px-3 py-1.5 rounded-lg border border-sage-400/60 dark:border-sage-800 text-sm hover:bg-sage-200 dark:hover:bg-sage-800"
            >
              Generate JSON
            </button>
            <button
              type="button"
              onClick={() => handleGenerate("html")}
              className="px-3 py-1.5 rounded-lg bg-sage-600 text-sage-100 text-sm hover:bg-sage-500 transition-colors"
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
            className="p-4 rounded-xl border border-sage-300 dark:border-sage-800 bg-white/80 dark:bg-sage-900"
          >
            <div className="flex items-center justify-between text-sm">
              <span className="font-semibold uppercase">{r.report_format} Report</span>
              <span className="text-xs text-sage-600 dark:text-sage-400">{r.created_at}</span>
            </div>
            <pre className="mt-2 p-3 rounded bg-sage-200/60 dark:bg-sage-950 text-xs overflow-x-auto max-h-48">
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
