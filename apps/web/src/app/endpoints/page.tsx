"use client";

import React, { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { api, EndpointItem } from "@/lib/api";

function EndpointsContent() {
  const params = useSearchParams();
  const assessmentId = params.get("assessmentId");
  const [endpoints, setEndpoints] = useState<EndpointItem[]>([]);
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
          const res = await api.listEndpoints(targetId);
          setEndpoints(res.items);
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load endpoints.");
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [assessmentId]);

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">Endpoint Explorer</h1>
      {loading && <p className="text-sm text-slate-500">Loading endpoints...</p>}
      {error && <p className="text-sm text-red-500">{error}</p>}
      {!loading && !error && endpoints.length === 0 && (
        <p className="text-sm text-slate-500">No endpoints found for this assessment.</p>
      )}
      {endpoints.length > 0 && (
        <div className="overflow-x-auto rounded-xl border border-lyra-400/50 dark:border-lyra-800 bg-white/90 dark:bg-lyra-900">
          <table className="w-full text-sm text-left">
            <thead className="bg-lyra-200/60 dark:bg-lyra-800/70 text-xs uppercase">
              <tr>
                <th className="px-4 py-3">Method</th>
                <th className="px-4 py-3">Path</th>
                <th className="px-4 py-3">Operation ID</th>
                <th className="px-4 py-3">Summary</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-lyra-400/40 dark:divide-lyra-800">
              {endpoints.map((ep) => (
                <tr key={ep.id}>
                  <td className="px-4 py-3 font-mono font-semibold">{ep.method}</td>
                  <td className="px-4 py-3 font-mono">{ep.path}</td>
                  <td className="px-4 py-3 text-lyra-600 dark:text-lyra-400">{ep.operation_id || "-"}</td>
                  <td className="px-4 py-3 text-lyra-600 dark:text-lyra-400">{ep.summary || "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export default function EndpointsPage() {
  return (
    <Suspense fallback={<p className="text-sm text-slate-500">Loading...</p>}>
      <EndpointsContent />
    </Suspense>
  );
}
