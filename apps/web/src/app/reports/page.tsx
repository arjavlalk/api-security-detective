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
  const [generating, setGenerating] = useState(false);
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
    setGenerating(true);
    setError(null);
    try {
      const created = await api.createReport(assessmentId, format);
      setReports((prev) => [created, ...prev]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate report.");
    } finally {
      setGenerating(false);
    }
  }

  function handleDownload(report: ReportItem) {
    const mime = report.report_format === "html" ? "text/html" : "application/json";
    const blob = new Blob([report.content], { type: `${mime};charset=utf-8` });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `asd-report-${report.id.slice(0, 8)}.${report.report_format}`;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Security Reports</h1>
          <p className="text-sm text-sage-600 dark:text-sage-400">
            Generate and download standalone JSON or HTML reports.
          </p>
        </div>
        {assessmentId && (
          <div className="flex gap-2">
            <button
              type="button"
              disabled={generating}
              onClick={() => handleGenerate("json")}
              className="px-3.5 py-2 rounded-xl border border-sage-400/60 dark:border-sage-800 text-sm font-medium hover:bg-sage-200 dark:hover:bg-sage-800 disabled:opacity-50"
            >
              Generate JSON
            </button>
            <button
              type="button"
              disabled={generating}
              onClick={() => handleGenerate("html")}
              className="px-3.5 py-2 rounded-xl bg-sage-600 text-sage-100 text-sm font-semibold hover:bg-sage-500 disabled:opacity-50 transition-colors"
            >
              Generate HTML
            </button>
          </div>
        )}
      </div>

      {loading && <p className="text-sm text-sage-600 dark:text-sage-400">Loading reports...</p>}
      {error && <p className="text-sm text-red-600 dark:text-red-400">{error}</p>}
      {!loading && !error && reports.length === 0 && (
        <div className="p-6 rounded-2xl border border-dashed border-sage-400 dark:border-sage-800 text-center">
          <p className="text-sm text-sage-600 dark:text-sage-400">
            No reports generated yet. Use the buttons above to export JSON or HTML.
          </p>
        </div>
      )}

      <div className="space-y-3">
        {reports.map((r) => (
          <div
            key={r.id}
            className="p-4 rounded-2xl border border-sage-300 dark:border-sage-800 bg-white/85 dark:bg-sage-900 space-y-2"
          >
            <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
              <div>
                <span className="font-semibold uppercase">{r.report_format} Report</span>
                <span className="ml-2 text-xs text-sage-600 dark:text-sage-400">
                  {new Date(r.created_at).toLocaleString()}
                </span>
              </div>
              <button
                type="button"
                onClick={() => handleDownload(r)}
                className="px-3 py-1 rounded-lg bg-sage-600 text-sage-100 text-xs font-semibold hover:bg-sage-500"
              >
                Download .{r.report_format}
              </button>
            </div>
            <pre className="p-3 rounded-xl bg-sage-200/60 dark:bg-sage-950 text-xs overflow-x-auto max-h-40 font-mono">
              {r.content.slice(0, 600)}
            </pre>
          </div>
        ))}
      </div>
    </div>
  );
}

export default function ReportsPage() {
  return (
    <Suspense fallback={<p className="text-sm text-sage-600 dark:text-sage-400">Loading...</p>}>
      <ReportsContent />
    </Suspense>
  );
}
