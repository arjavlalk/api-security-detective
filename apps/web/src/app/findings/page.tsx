"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { api, FindingItem } from "@/lib/api";

function FindingsContent() {
  const params = useSearchParams();
  const assessmentId = params.get("assessmentId");
  const [findings, setFindings] = useState<FindingItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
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
  }, [assessmentId]);

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">Findings</h1>
      {loading && <p className="text-sm text-slate-500">Loading findings...</p>}
      {error && <p className="text-sm text-red-500">{error}</p>}
      {!loading && !error && findings.length === 0 && (
        <p className="text-sm text-slate-500">No findings recorded.</p>
      )}
      <div className="space-y-3">
        {findings.map((f) => (
          <Link
            key={f.id}
            href={`/findings/${f.id}`}
            className="block p-4 rounded-xl border border-lyra-400/50 dark:border-lyra-800 bg-white/90 dark:bg-lyra-900 hover:border-lyra-600 dark:hover:border-lyra-400 transition-colors"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="font-mono text-xs px-2 py-0.5 rounded bg-lyra-200/70 dark:bg-lyra-800">
                  {f.rule_id}
                </span>
                <span className="font-semibold">{f.title}</span>
              </div>
              <div className="flex gap-2 text-xs">
                <span className="uppercase font-semibold">{f.severity}</span>
                <span className="text-lyra-600 dark:text-lyra-400">conf: {f.confidence}</span>
                <span className="text-lyra-600 dark:text-lyra-400">{f.status}</span>
              </div>
            </div>
            <p className="text-xs text-lyra-600 dark:text-lyra-400 mt-1 font-mono">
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
    <Suspense fallback={<p className="text-sm text-slate-500">Loading...</p>}>
      <FindingsContent />
    </Suspense>
  );
}
