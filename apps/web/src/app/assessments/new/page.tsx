"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";

export default function NewAssessmentPage() {
  const router = useRouter();
  const [name, setName] = useState("");
  const [targetUrl, setTargetUrl] = useState("");
  const [authorizedHosts, setAuthorizedHosts] = useState("");
  const [specContent, setSpecContent] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const hosts = authorizedHosts
        .split(",")
        .map((h) => h.trim())
        .filter(Boolean);
      const created = await api.createAssessment({
        name,
        target_base_url: targetUrl || undefined,
        authorized_hosts: hosts,
      });
      if (specContent.trim()) {
        await api.uploadSpec(created.id, specContent);
        await api.analyzeAssessment(created.id);
      }
      router.push(`/findings?assessmentId=${created.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create assessment.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="max-w-2xl space-y-6">
      <h1 className="text-2xl font-bold">New Assessment</h1>
      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="block text-sm font-medium mb-1">Assessment Name</label>
          <input
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Orders API v2 Security Review"
            className="w-full px-3 py-2 rounded-lg border border-lyra-400/60 dark:border-lyra-800 bg-white/90 dark:bg-lyra-900 text-sm"
          />
        </div>
        <div>
          <label className="block text-sm font-medium mb-1">
            Target Base URL (optional, for controlled live testing)
          </label>
          <input
            value={targetUrl}
            onChange={(e) => setTargetUrl(e.target.value)}
            placeholder="https://staging.api.example.test"
            className="w-full px-3 py-2 rounded-lg border border-lyra-400/60 dark:border-lyra-800 bg-white/90 dark:bg-lyra-900 text-sm"
          />
        </div>
        <div>
          <label className="block text-sm font-medium mb-1">
            Authorized Hosts (comma-separated allowlist)
          </label>
          <input
            value={authorizedHosts}
            onChange={(e) => setAuthorizedHosts(e.target.value)}
            placeholder="staging.api.example.test"
            className="w-full px-3 py-2 rounded-lg border border-lyra-400/60 dark:border-lyra-800 bg-white/90 dark:bg-lyra-900 text-sm"
          />
        </div>
        <div>
          <label className="block text-sm font-medium mb-1">OpenAPI 3.x Spec (JSON or YAML)</label>
          <textarea
            rows={10}
            value={specContent}
            onChange={(e) => setSpecContent(e.target.value)}
            placeholder="Paste OpenAPI 3.x YAML or JSON..."
            className="w-full px-3 py-2 rounded-lg border border-lyra-400/60 dark:border-lyra-800 bg-white/90 dark:bg-lyra-900 font-mono text-xs"
          />
        </div>
        {error && <p className="text-sm text-red-500">{error}</p>}
        <button
          type="submit"
          disabled={submitting}
          className="px-4 py-2 rounded-lg bg-lyra-800 text-lyra-200 text-sm font-medium hover:bg-lyra-600 disabled:opacity-50 transition-colors"
        >
          {submitting ? "Creating & Analyzing..." : "Create & Analyze"}
        </button>
      </form>
    </div>
  );
}
