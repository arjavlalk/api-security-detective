"use client";

import React, { Suspense, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { api, FindingItem, hasSessionToken } from "@/lib/api";

function severityBadgeClass(sev: string): string {
  switch (sev) {
    case "critical":
    case "high":
      return "bg-red-100 text-red-800 dark:bg-red-950/60 dark:text-red-200";
    case "medium":
      return "bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-200";
    default:
      return "bg-sage-200 text-sage-900 dark:bg-sage-800 dark:text-sage-200";
  }
}

function FindingsContent() {
  const router = useRouter();
  const params = useSearchParams();
  const assessmentId = params.get("assessmentId");
  const [findings, setFindings] = useState<FindingItem[]>([]);
  const [query, setQuery] = useState("");
  const [severityFilter, setSeverityFilter] = useState("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!hasSessionToken()) {
      router.replace("/settings?next=/findings");
      return;
    }
    async function load() {
      try {
        let targetId = assessmentId;
        if (!targetId) {
          const list = await api.listAssessments();
          targetId = list.items[0]?.id ?? null;
        }
        if (targetId) {
          const res = await api.listFindings(targetId);
          setFindings(res.items);
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load findings.");
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [assessmentId, router]);

  const filtered = useMemo(() => {
    return findings.filter((f) => {
      if (severityFilter !== "all" && f.severity !== severityFilter) return false;
      if (!query.trim()) return true;
      const q = query.toLowerCase();
      return (
        f.title.toLowerCase().includes(q) ||
        f.rule_id.toLowerCase().includes(q) ||
        (f.affected_path ?? "").toLowerCase().includes(q)
      );
    });
  }, [findings, query, severityFilter]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Security Findings</h1>
          <p className="text-sm text-sage-600 dark:text-sage-400">
            Click any finding to inspect evidence and recommended fixes.
          </p>
        </div>
        <span className="text-xs font-medium text-sage-600 dark:text-sage-400">
          Showing {filtered.length} of {findings.length}
        </span>
      </div>

      {findings.length > 0 && (
        <div className="flex flex-wrap gap-3">
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter by rule, title, or endpoint path..."
            className="flex-1 min-w-[200px] px-3.5 py-2 rounded-xl border border-sage-400/60 dark:border-sage-800 bg-white/85 dark:bg-sage-900 text-sm"
          />
          <select
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value)}
            className="px-3.5 py-2 rounded-xl border border-sage-400/60 dark:border-sage-800 bg-white/85 dark:bg-sage-900 text-sm"
          >
            <option value="all">All severities</option>
            <option value="critical">Critical</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>
        </div>
      )}

      {loading && <p className="text-sm text-sage-600 dark:text-sage-400">Loading findings...</p>}
      {error && <p className="text-sm text-red-600 dark:text-red-400">{error}</p>}
      {!loading && !error && findings.length === 0 && (
        <div className="p-6 rounded-2xl border border-dashed border-sage-400 dark:border-sage-800 text-center space-y-2">
          <p className="font-medium">No findings recorded yet</p>
          <p className="text-sm text-sage-600 dark:text-sage-400">
            Run a scan in New Scan to inspect an OpenAPI specification.
          </p>
        </div>
      )}

      <div className="space-y-3">
        {filtered.map((f) => (
          <Link
            key={f.id}
            href={`/findings/${f.id}`}
            className="block p-4 rounded-2xl border border-sage-300 dark:border-sage-800 bg-white/85 dark:bg-sage-900 hover:border-sage-600 dark:hover:border-sage-400 transition-colors"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2.5">
                <span className="font-mono text-xs px-2 py-0.5 rounded-md bg-sage-200 dark:bg-sage-800 font-semibold">
                  {f.rule_id}
                </span>
                <span className="font-semibold text-sm">{f.title}</span>
              </div>
              <div className="flex items-center gap-2 text-xs">
                <span
                  className={`px-2 py-0.5 rounded-full font-semibold uppercase ${severityBadgeClass(f.severity)}`}
                >
                  {f.severity}
                </span>
                <span className="text-sage-600 dark:text-sage-400">{f.status.replace("_", " ")}</span>
              </div>
            </div>
            <p className="text-xs text-sage-600 dark:text-sage-400 mt-1.5 font-mono">
              {f.affected_method} {f.affected_path}
            </p>
          </Link>
        ))}
      </div>
    </div>
  );
}

export default function FindingsPage() {
  return (
    <Suspense fallback={<p className="text-sm text-sage-600 dark:text-sage-400">Loading...</p>}>
      <FindingsContent />
    </Suspense>
  );
}
