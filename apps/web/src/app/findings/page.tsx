"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { api, FindingItem, hasSessionToken } from "@/lib/api";

function FindingsContent() {
  const router = useRouter();
  const params = useSearchParams();
  const assessmentId = params.get("assessmentId");
  const [findings, setFindings] = useState<FindingItem[]>([]);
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
            className="block p-4 rounded-xl border border-sage-300 dark:border-sage-800 bg-white/80 dark:bg-sage-900 hover:border-sage-600 dark:hover:border-sage-400 transition-colors"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="font-mono text-xs px-2 py-0.5 rounded bg-sage-200 dark:bg-sage-800">
                  {f.rule_id}
                </span>
                <span className="font-semibold">{f.title}</span>
              </div>
              <div className="flex gap-2 text-xs">
                <span className="uppercase font-semibold">{f.severity}</span>
                <span className="text-sage-600 dark:text-sage-400">conf: {f.confidence}</span>
                <span className="text-sage-600 dark:text-sage-400">{f.status}</span>
              </div>
            </div>
            <p className="text-xs text-sage-600 dark:text-sage-400 mt-1 font-mono">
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
