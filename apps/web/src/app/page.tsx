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
          <p className="text-sm text-lyra-600 dark:text-lyra-400">
            Live assessment totals and verified finding distribution from your API backend.
          </p>
        </div>
        <Link
          href="/assessments/new"
          className="px-4 py-2 rounded-lg bg-lyra-800 text-lyra-200 text-sm font-medium hover:bg-lyra-600 transition-colors"
        >
          New Assessment
        </Link>
      </div>

      {loading && <p className="text-sm text-lyra-600 dark:text-lyra-400">Loading assessments...</p>}
      {error && (
        <div className="p-4 rounded-lg border border-lyra-600/40 bg-white/80 dark:bg-lyra-900 dark:border-lyra-800 text-sm">
          <p className="font-medium">Sign in required</p>
          <p className="text-lyra-600 dark:text-lyra-400 mt-1">{error}</p>
          <Link href="/settings" className="text-lyra-800 dark:text-lyra-200 underline mt-2 inline-block">
            Go to Settings to Sign In or Register
          </Link>
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="p-4 rounded-xl border border-lyra-400/50 dark:border-lyra-800 bg-white/90 dark:bg-lyra-900">
          <p className="text-xs uppercase text-lyra-600 dark:text-lyra-400">Total Assessments</p>
          <p className="text-3xl font-bold mt-1">{assessments.length}</p>
        </div>
        <div className="p-4 rounded-xl border border-lyra-400/50 dark:border-lyra-800 bg-white/90 dark:bg-lyra-900">
          <p className="text-xs uppercase text-lyra-600 dark:text-lyra-400">Latest Assessment Findings</p>
          <p className="text-3xl font-bold mt-1">{findings.length}</p>
        </div>
        <div className="p-4 rounded-xl border border-lyra-400/50 dark:border-lyra-800 bg-white/90 dark:bg-lyra-900">
          <p className="text-xs uppercase text-lyra-600 dark:text-lyra-400">High / Critical</p>
          <p className="text-3xl font-bold mt-1">
            {(severityCounts.high ?? 0) + (severityCounts.critical ?? 0)}
          </p>
        </div>
      </div>

      {!loading && !error && assessments.length === 0 && (
        <div className="p-8 text-center rounded-xl border border-dashed border-lyra-600/50 dark:border-lyra-800">
          <p className="font-medium">No assessments yet</p>
          <p className="text-sm text-lyra-600 dark:text-lyra-400 mt-1">
            Create an assessment and upload an OpenAPI 3.x specification to begin.
          </p>
        </div>
      )}
    </div>
  );
}
