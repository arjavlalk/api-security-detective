"use client";

import React, { useEffect, useState } from "react";
import { api, EndpointItem } from "@/lib/api";

const DEFAULT_ROLES = ["anonymous", "standard_user", "secondary_user", "admin"] as const;

export default function AuthorizationMatrixPage() {
  const [endpoints, setEndpoints] = useState<EndpointItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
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
  }, []);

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
        <div className="overflow-x-auto rounded-xl border border-lyra-400/50 dark:border-lyra-800 bg-white/90 dark:bg-lyra-900">
          <table className="w-full text-sm text-left">
            <thead className="bg-lyra-200/60 dark:bg-lyra-800/70 text-xs uppercase">
              <tr>
                <th className="px-4 py-3">Endpoint</th>
                {DEFAULT_ROLES.map((role) => (
                  <th key={role} className="px-4 py-3">
                    {role}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-lyra-400/40 dark:divide-lyra-800">
              {endpoints.map((ep) => (
                <tr key={ep.id}>
                  <td className="px-4 py-3 font-mono">
                    {ep.method} {ep.path}
                  </td>
                  {DEFAULT_ROLES.map((role) => (
                    <td key={role} className="px-4 py-3 text-xs text-lyra-600 dark:text-lyra-400">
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
