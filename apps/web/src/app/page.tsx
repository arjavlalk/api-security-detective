"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { api, Assessment, FindingItem } from "@/lib/api";

export default function OverviewPage() {
  const [assessments, setAssessments] = useState<Assessment[]>([]);
  const [findings, setFindings] = useState<FindingItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const res = await api.listAssessments();
        if (!active) return;
        setAssessments(res.items);
        if (res.items.length > 0) {
          const fRes = await api.listFindings(res.items[0].id);
          if (active) setFindings(fRes.items);
        }
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : "Failed to load overview.");
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => {
      active = false;
    };
  }, []);

  const severityCounts = findings.reduce<Record<string, number>>((acc, item) => {
    acc[item.severity] = (acc[item.severity] ?? 0) + 1;
    return acc;
  }, {});

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Security Overview</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Live assessment totals and verified finding distribution from your API backend.
          </p>
        </div>
        <Link
          href="/assessments/new"
          className="px-4 py-2 rounded-lg bg-emerald-600 text-white text-sm font-medium hover:bg-emerald-500"
        >
          New Assessment
        </Link>
      </div>

      {loading && <p className="text-sm text-slate-500">Loading assessments...</p>}
      {error && (
        <div className="p-4 rounded-lg border border-amber-300 bg-amber-50 dark:bg-amber-950/40 dark:border-amber-800 text-sm">
          <p className="font-medium">Backend connection required</p>
          <p className="text-slate-600 dark:text-slate-300 mt-1">{error}</p>
          <Link href="/settings" className="text-emerald-600 dark:text-emerald-400 underline mt-2 inline-block">
            Configure API URL &amp; token in Settings
          </Link>
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
          <p className="text-xs uppercase text-slate-500">Total Assessments</p>
          <p className="text-3xl font-bold mt-1">{assessments.length}</p>
        </div>
        <div className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
          <p className="text-xs uppercase text-slate-500">Latest Assessment Findings</p>
          <p className="text-3xl font-bold mt-1">{findings.length}</p>
        </div>
        <div className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
          <p className="text-xs uppercase text-slate-500">High / Critical</p>
          <p className="text-3xl font-bold mt-1">
            {(severityCounts.high ?? 0) + (severityCounts.critical ?? 0)}
          </p>
        </div>
      </div>

      {!loading && !error && assessments.length === 0 && (
        <div className="p-8 text-center rounded-xl border border-dashed border-slate-300 dark:border-slate-700">
          <p className="font-medium">No assessments yet</p>
          <p className="text-sm text-slate-500 mt-1">
            Create an assessment and upload an OpenAPI 3.x specification to begin.
          </p>
        </div>
      )}
    </div>
  );
}
