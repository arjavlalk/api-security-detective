"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { api, Assessment, FindingItem, hasSessionToken } from "@/lib/api";

export default function OverviewPage() {
  const router = useRouter();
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
      router.replace("/settings");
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
        if (active) setError(err instanceof Error ? err.message : "Could not load overview.");
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => {
      active = false;
    };
  }, [router]);

  if (!signedIn) {
    return null;
  }

  const severityCounts = findings.reduce<Record<string, number>>((acc, item) => {
    acc[item.severity] = (acc[item.severity] ?? 0) + 1;
    return acc;
  }, {});

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">API Security Overview</h1>
          <p className="text-sm text-sage-600 dark:text-sage-400 mt-1">
            Upload an OpenAPI spec, inspect discovered endpoints and findings, and export reports.
          </p>
        </div>
        <Link
          href={signedIn ? "/assessments/new" : "/settings?next=/assessments/new"}
          className="px-4 py-2.5 rounded-xl bg-sage-600 text-sage-100 text-sm font-semibold hover:bg-sage-500 transition-colors"
        >
          {signedIn ? "Start New Scan" : "Sign In to Start"}
        </Link>
      </div>

      {!loading && !signedIn && (
        <div className="p-6 rounded-2xl border border-sage-300 dark:border-sage-800 bg-white/85 dark:bg-sage-900 space-y-3">
          <h2 className="text-base font-semibold">Welcome! Sign in to save your scans</h2>
          <p className="text-sm text-sage-600 dark:text-sage-400">
            Your assessments, endpoints, and security reports are private to your account. Sign in
            with Google or email to get started in seconds.
          </p>
          <Link
            href="/settings?next=/assessments/new"
            className="inline-block px-4 py-2 rounded-xl bg-sage-600 text-sage-100 text-sm font-semibold hover:bg-sage-500 transition-colors"
          >
            Sign In or Create Account
          </Link>
        </div>
      )}

      {loading && <p className="text-sm text-sage-600 dark:text-sage-400">Loading your workspace...</p>}
      {error && (
        <div className="p-4 rounded-xl border border-sage-400/60 bg-sage-200/70 dark:bg-sage-900 text-sm">
          <p className="text-sage-900 dark:text-sage-200">{error}</p>
        </div>
      )}

      {signedIn && !loading && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="p-5 rounded-2xl border border-sage-300 dark:border-sage-800 bg-white/85 dark:bg-sage-900">
              <p className="text-xs font-medium text-sage-600 dark:text-sage-400">Total Scans</p>
              <p className="text-3xl font-bold mt-1">{assessments.length}</p>
            </div>
            <div className="p-5 rounded-2xl border border-sage-300 dark:border-sage-800 bg-white/85 dark:bg-sage-900">
              <p className="text-xs font-medium text-sage-600 dark:text-sage-400">Latest Findings</p>
              <p className="text-3xl font-bold mt-1">{findings.length}</p>
            </div>
            <div className="p-5 rounded-2xl border border-sage-600 bg-sage-600 text-sage-100">
              <p className="text-xs font-medium opacity-90">High &amp; Critical</p>
              <p className="text-3xl font-bold mt-1">
                {(severityCounts.high ?? 0) + (severityCounts.critical ?? 0)}
              </p>
            </div>
          </div>

          {!error && assessments.length === 0 && (
            <div className="p-8 text-center rounded-2xl border border-dashed border-sage-400 dark:border-sage-800 bg-white/40 dark:bg-sage-900/40 space-y-3">
              <p className="font-semibold">No scans yet</p>
              <p className="text-sm text-sage-600 dark:text-sage-400">
                Upload an OpenAPI 3.x YAML or JSON file (or try our built-in sample spec) to see
                your first security report.
              </p>
              <Link
                href="/assessments/new"
                className="inline-block px-4 py-2 rounded-xl bg-sage-600 text-sage-100 text-sm font-semibold hover:bg-sage-500 transition-colors"
              >
                Create First Scan
              </Link>
            </div>
          )}
        </>
      )}
    </div>
  );
}
