"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { api, Assessment, FindingItem, hasSessionToken } from "@/lib/api";

export default function OverviewPage() {
  const [assessments, setAssessments] = useState<Assessment[]>([]);
  const [findings, setFindings] = useState<FindingItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [signedIn, setSignedIn] = useState(false);

  useEffect(() => {
    let active = true;
    const isAuth = hasSessionToken();
    setSignedIn(isAuth);
    if (!isAuth) {
      setLoading(false);
      setError("Please sign in to view your assessments and findings.");
      return;
    }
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
          <p className="text-sm text-sage-600 dark:text-sage-400">
            Live assessment totals and verified finding distribution from your API backend.
          </p>
        </div>
        <Link
          href={signedIn ? "/assessments/new" : "/settings?next=/assessments/new"}
          className="px-4 py-2 rounded-lg bg-sage-600 text-sage-100 text-sm font-medium hover:bg-sage-500 transition-colors"
        >
          New Assessment
        </Link>
      </div>

      {loading && <p className="text-sm text-sage-600 dark:text-sage-400">Loading assessments...</p>}
      {error && (
        <div className="p-4 rounded-xl border border-sage-400/60 bg-sage-200/70 dark:bg-sage-900 dark:border-sage-800 text-sm">
          <p className="font-medium">Sign in required</p>
          <p className="text-sage-600 dark:text-sage-400 mt-1">{error}</p>
          <Link href="/settings" className="text-sage-600 dark:text-sage-200 font-semibold underline mt-2 inline-block">
            Go to Step 2: Account to Sign In or Register
          </Link>
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="p-5 rounded-xl border border-sage-300 dark:border-sage-800 bg-white/80 dark:bg-sage-900">
          <p className="text-xs uppercase text-sage-600 dark:text-sage-400">Total Assessments</p>
          <p className="text-3xl font-bold mt-1">{assessments.length}</p>
        </div>
        <div className="p-5 rounded-xl border border-sage-300 dark:border-sage-800 bg-white/80 dark:bg-sage-900">
          <p className="text-xs uppercase text-sage-600 dark:text-sage-400">Latest Assessment Findings</p>
          <p className="text-3xl font-bold mt-1">{findings.length}</p>
        </div>
        <div className="p-5 rounded-xl border border-sage-600 bg-sage-600 text-sage-100">
          <p className="text-xs uppercase opacity-85">High / Critical</p>
          <p className="text-3xl font-bold mt-1">
            {(severityCounts.high ?? 0) + (severityCounts.critical ?? 0)}
          </p>
        </div>
      </div>

      {!loading && !error && assessments.length === 0 && (
        <div className="p-8 text-center rounded-xl border border-dashed border-sage-400 dark:border-sage-800">
          <p className="font-medium">No assessments yet</p>
          <p className="text-sm text-sage-600 dark:text-sage-400 mt-1">
            Create an assessment and upload an OpenAPI 3.x specification to begin.
          </p>
        </div>
      )}
    </div>
  );
}
