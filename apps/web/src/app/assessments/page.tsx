"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { api, Assessment } from "@/lib/api";

export default function AssessmentsPage() {
  const [items, setItems] = useState<Assessment[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .listAssessments()
      .then((res) => setItems(res.items))
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load assessments."))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Assessments</h1>
        <Link
          href="/assessments/new"
          className="px-4 py-2 rounded-lg bg-lyra-800 text-lyra-200 text-sm font-medium hover:bg-lyra-600 transition-colors"
        >
          New Assessment
        </Link>
      </div>
      {loading && <p className="text-sm text-slate-500">Loading assessments...</p>}
      {error && <p className="text-sm text-red-500">{error}</p>}
      {!loading && !error && items.length === 0 && (
        <p className="text-sm text-slate-500">No assessments found.</p>
      )}
      <div className="space-y-3">
        {items.map((a) => (
          <div
            key={a.id}
            className="p-4 rounded-xl border border-lyra-400/50 dark:border-lyra-800 bg-white/90 dark:bg-lyra-900 flex flex-wrap items-center justify-between gap-4"
          >
            <div>
              <h2 className="font-semibold">{a.name}</h2>
              <p className="text-xs text-lyra-600 dark:text-lyra-400 mt-0.5">
                Status: {a.status} &middot; Target: {a.target_base_url || "Static spec only"}
              </p>
            </div>
            <div className="flex gap-2 text-xs">
              <Link
                href={`/endpoints?assessmentId=${a.id}`}
                className="px-3 py-1.5 rounded-lg border border-lyra-400/60 dark:border-lyra-800 hover:bg-lyra-200/60 dark:hover:bg-lyra-800"
              >
                Endpoints
              </Link>
              <Link
                href={`/findings?assessmentId=${a.id}`}
                className="px-3 py-1.5 rounded-lg border border-lyra-400/60 dark:border-lyra-800 hover:bg-lyra-200/60 dark:hover:bg-lyra-800"
              >
                Findings
              </Link>
              <Link
                href={`/reports?assessmentId=${a.id}`}
                className="px-3 py-1.5 rounded-lg border border-lyra-400/60 dark:border-lyra-800 hover:bg-lyra-200/60 dark:hover:bg-lyra-800"
              >
                Reports
              </Link>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
