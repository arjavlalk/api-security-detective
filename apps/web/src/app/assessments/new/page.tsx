"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { api, hasSessionToken } from "@/lib/api";

const SAMPLE_SPEC = `openapi: "3.0.3"
info:
  title: Sample Orders API
  version: "1.0.0"
paths:
  /auth/login:
    post:
      operationId: loginUser
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              properties:
                username: { type: string }
                password: { type: string, maxLength: 128 }
      responses:
        "200":
          description: Login token
          content:
            application/json:
              schema:
                type: object
                properties:
                  access_token: { type: string }
  /orders/{id}:
    delete:
      operationId: deleteOrder
      parameters:
        - name: id
          in: path
          required: true
          schema: { type: string }
      responses:
        "204": { description: Deleted }
`;

export default function NewAssessmentPage() {
  const router = useRouter();
  const [authorized, setAuthorized] = useState<boolean | null>(null);
  const [name, setName] = useState("");
  const [targetUrl, setTargetUrl] = useState("");
  const [authorizedHosts, setAuthorizedHosts] = useState("");
  const [specContent, setSpecContent] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!hasSessionToken()) {
      setAuthorized(false);
      router.replace("/settings?next=/assessments/new");
    } else {
      setAuthorized(true);
    }
  }, [router]);

  function handleFileUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    if (!name) {
      setName(file.name.replace(/\.(ya?ml|json)$/i, ""));
    }
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === "string") {
        setSpecContent(reader.result);
      }
    };
    reader.readAsText(file);
  }

  function handleLoadSample() {
    if (!name) setName("Sample Orders API");
    setSpecContent(SAMPLE_SPEC);
  }

  if (authorized !== true) {
    return (
      <div className="max-w-md p-6 rounded-2xl border border-sage-300 dark:border-sage-800 bg-white/85 dark:bg-sage-900 space-y-3">
        <h1 className="text-lg font-bold">Sign in required</h1>
        <p className="text-sm text-sage-600 dark:text-sage-400">
          Please sign in or create an account before starting a new scan.
        </p>
        <Link
          href="/settings?next=/assessments/new"
          className="inline-block px-4 py-2 rounded-xl bg-sage-600 text-sage-100 text-sm font-semibold"
        >
          Go to Sign In
        </Link>
      </div>
    );
  }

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
      <div>
        <h1 className="text-2xl font-bold tracking-tight">New Security Scan</h1>
        <p className="text-sm text-sage-600 dark:text-sage-400 mt-1">
          Upload or paste your OpenAPI 3.x specification to discover endpoints and security issues.
        </p>
      </div>

      <form
        onSubmit={handleSubmit}
        className="p-6 rounded-2xl border border-sage-300 dark:border-sage-800 bg-white/85 dark:bg-sage-900 space-y-5"
      >
        <div>
          <label className="block text-sm font-medium mb-1.5">Scan Name</label>
          <input
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="e.g. Orders API v2"
            className="w-full px-3.5 py-2.5 rounded-xl border border-sage-400/60 dark:border-sage-800 bg-white dark:bg-sage-950 text-sm"
          />
        </div>

        <div className="space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <label className="block text-sm font-medium">OpenAPI 3.x Spec (YAML or JSON)</label>
            <div className="flex items-center gap-2">
              <label className="cursor-pointer px-3 py-1 rounded-lg border border-sage-400/60 dark:border-sage-800 text-xs font-medium hover:bg-sage-200 dark:hover:bg-sage-800">
                Upload File
                <input
                  type="file"
                  accept=".yaml,.yml,.json"
                  onChange={handleFileUpload}
                  className="hidden"
                />
              </label>
              <button
                type="button"
                onClick={handleLoadSample}
                className="px-3 py-1 rounded-lg border border-sage-400/60 dark:border-sage-800 text-xs font-medium hover:bg-sage-200 dark:hover:bg-sage-800"
              >
                Load Sample Spec
              </button>
            </div>
          </div>
          <textarea
            required
            rows={10}
            value={specContent}
            onChange={(e) => setSpecContent(e.target.value)}
            placeholder="Paste OpenAPI 3.x YAML or JSON, upload a file, or click Load Sample Spec..."
            className="w-full px-3.5 py-2.5 rounded-xl border border-sage-400/60 dark:border-sage-800 bg-white dark:bg-sage-950 font-mono text-xs"
          />
        </div>

        <details className="p-3.5 rounded-xl border border-sage-300 dark:border-sage-800 bg-sage-100/50 dark:bg-sage-950/40">
          <summary className="cursor-pointer text-xs font-semibold text-sage-800 dark:text-sage-200">
            Optional: Live Authorization Testing Scope
          </summary>
          <div className="mt-3 space-y-3">
            <div>
              <label className="block text-xs font-medium mb-1">Target Base URL</label>
              <input
                value={targetUrl}
                onChange={(e) => setTargetUrl(e.target.value)}
                placeholder="https://staging.api.example.com"
                className="w-full px-3 py-2 rounded-lg border border-sage-400/60 dark:border-sage-800 bg-white dark:bg-sage-950 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">
                Authorized Hosts (comma-separated allowlist)
              </label>
              <input
                value={authorizedHosts}
                onChange={(e) => setAuthorizedHosts(e.target.value)}
                placeholder="staging.api.example.com"
                className="w-full px-3 py-2 rounded-lg border border-sage-400/60 dark:border-sage-800 bg-white dark:bg-sage-950 text-sm"
              />
            </div>
          </div>
        </details>

        {error && <p className="text-sm text-red-600 dark:text-red-400">{error}</p>}

        <button
          type="submit"
          disabled={submitting}
          className="w-full sm:w-auto px-5 py-2.5 rounded-xl bg-sage-600 text-sage-100 text-sm font-semibold hover:bg-sage-500 disabled:opacity-50 transition-colors"
        >
          {submitting ? "Scanning Specification..." : "Scan & Analyze"}
        </button>
      </form>
    </div>
  );
}
