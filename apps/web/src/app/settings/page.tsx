"use client";

import React, { useEffect, useState } from "react";

export default function SettingsPage() {
  const [apiUrl, setApiUrl] = useState("http://localhost:8000/api/v1");
  const [sessionToken, setSessionToken] = useState("");
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    const storedUrl = window.localStorage.getItem("asd_api_url");
    if (storedUrl) setApiUrl(storedUrl);
  }, []);

  function handleSave(e: React.FormEvent) {
    e.preventDefault();
    window.localStorage.setItem("asd_api_url", apiUrl);
    if (sessionToken.trim()) {
      window.sessionStorage.setItem("asd_session_token", sessionToken.trim());
    }
    setSessionToken("");
    setSaved(true);
    setTimeout(() => setSaved(false), 2500);
  }

  return (
    <div className="max-w-xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Settings</h1>
        <p className="text-sm text-slate-500">
          Configure your FastAPI backend URL and session token. Target test credentials are never
          stored in browser storage.
        </p>
      </div>
      <form onSubmit={handleSave} className="space-y-4">
        <div>
          <label className="block text-sm font-medium mb-1">API Base URL</label>
          <input
            value={apiUrl}
            onChange={(e) => setApiUrl(e.target.value)}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
          />
        </div>
        <div>
          <label className="block text-sm font-medium mb-1">Session API Token</label>
          <input
            type="password"
            value={sessionToken}
            onChange={(e) => setSessionToken(e.target.value)}
            placeholder="Paste bearer token for this browser session"
            className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
          />
        </div>
        <button
          type="submit"
          className="px-4 py-2 rounded-lg bg-emerald-600 text-white text-sm font-medium hover:bg-emerald-500"
        >
          Save Settings
        </button>
        {saved && <span className="ml-3 text-sm text-emerald-500">Saved.</span>}
      </form>
    </div>
  );
}
