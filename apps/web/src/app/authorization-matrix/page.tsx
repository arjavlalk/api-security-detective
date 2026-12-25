"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api, EndpointItem, hasSessionToken } from "@/lib/api";

const DEFAULT_ROLES = ["anonymous", "standard_user", "secondary_user", "admin"] as const;

export default function AuthorizationMatrixPage() {
  const router = useRouter();
  const [endpoints, setEndpoints] = useState<EndpointItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!hasSessionToken()) {
      router.replace("/settings?next=/authorization-matrix");
      return;
    }
    async function load() {
      try {
        const list = await api.listAssessments();
        if (list.items[0]) {
          const epRes = await api.listEndpoints(list.items[0].id);
          setEndpoints(epRes.items);
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load authorization matrix.");
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [router]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-bold">Authorization Matrix</h1>
        <p className="text-sm text-slate-500">
          Expected access policy matrix across controlled test identities and discovered endpoints.
        </p>
      </div>
      {loading && <p className="text-sm text-slate-500">Loading endpoints...</p>}
      {error && <p className="text-sm text-red-500">{error}</p>}
      {!loading && !error && endpoints.length === 0 && (
        <p className="text-sm text-slate-500">
          Upload an OpenAPI specification to populate the authorization matrix.
        </p>
      )}
      {endpoints.length > 0 && (
        <div className="overflow-x-auto rounded-xl border border-sage-300 dark:border-sage-800 bg-white/80 dark:bg-sage-900">
          <table className="w-full text-sm text-left">
            <thead className="bg-sage-200 dark:bg-sage-800/70 text-xs uppercase">
              <tr>
                <th className="px-4 py-3">Endpoint</th>
                {DEFAULT_ROLES.map((role) => (
                  <th key={role} className="px-4 py-3">
                    {role}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-sage-300/60 dark:divide-sage-800">
              {endpoints.map((ep) => (
                <tr key={ep.id}>
                  <td className="px-4 py-3 font-mono">
                    {ep.method} {ep.path}
                  </td>
                  {DEFAULT_ROLES.map((role) => (
                    <td key={role} className="px-4 py-3 text-xs text-sage-600 dark:text-sage-400">
                      {role === "anonymous" ? "policy-dependent" : "configure"}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
