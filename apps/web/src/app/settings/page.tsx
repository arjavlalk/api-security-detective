"use client";

import React, { Suspense, useCallback, useEffect, useRef, useState } from "react";
import Script from "next/script";
import { useRouter, useSearchParams } from "next/navigation";
import { api, getApiBaseUrl, getDefaultApiBaseUrl, hasSessionToken, setSessionToken } from "@/lib/api";

declare global {
  interface Window {
    google?: {
      accounts: {
        id: {
          initialize: (config: {
            client_id: string;
            callback: (response: { credential?: string }) => void;
          }) => void;
          renderButton: (
            parent: HTMLElement,
            options: { theme?: string; size?: string; width?: number }
          ) => void;
        };
      };
    };
  }
}

function getSafeNextPath(raw: string | null): string | null {
  if (!raw) return null;
  return raw.startsWith("/") && !raw.startsWith("//") ? raw : null;
}

function SettingsContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const nextPath = getSafeNextPath(searchParams.get("next"));
  const googleClientId = process.env.NEXT_PUBLIC_GOOGLE_CLIENT_ID ?? "";
  const googleBtnRef = useRef<HTMLDivElement | null>(null);

  const [apiUrl, setApiUrl] = useState("");
  const [signedIn, setSignedIn] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const initGoogleButton = useCallback(() => {
    if (!googleClientId || signedIn || !window.google || !googleBtnRef.current) return;
    googleBtnRef.current.innerHTML = "";
    window.google.accounts.id.initialize({
      client_id: googleClientId,
      callback: async (response: { credential?: string }) => {
        if (!response.credential) return;
        setSubmitting(true);
        setErrorMsg(null);
        try {
          const res = await api.googleLogin(response.credential);
          setSessionToken(res.access_token, res.expires_at ?? null);
          setSignedIn(true);
          router.push(nextPath ?? "/");
        } catch (err) {
          setErrorMsg(err instanceof Error ? err.message : "Google Sign-In failed.");
        } finally {
          setSubmitting(false);
        }
      },
    });
    window.google.accounts.id.renderButton(googleBtnRef.current, {
      theme: "outline",
      size: "large",
      width: 320,
    });
  }, [googleClientId, nextPath, router, signedIn]);

  useEffect(() => {
    setApiUrl(getApiBaseUrl());
    setSignedIn(hasSessionToken());
  }, []);

  useEffect(() => {
    initGoogleButton();
  }, [initGoogleButton]);

  function handleSaveUrl(e: React.FormEvent) {
    e.preventDefault();
    window.localStorage.setItem("asd_api_url", apiUrl.trim());
    setStatusMsg("API Base URL saved.");
    setErrorMsg(null);
  }

  function handleResetUrl() {
    window.localStorage.removeItem("asd_api_url");
    const def = getDefaultApiBaseUrl();
    setApiUrl(def);
    setStatusMsg("Reset API Base URL to default.");
    setErrorMsg(null);
  }

  function handleSignOut() {
    setSessionToken(null);
    setSignedIn(false);
    setStatusMsg("Signed out.");
  }

  if (signedIn) {
    return (
      <div className="max-w-xl space-y-6">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Account &amp; Settings</h1>
          <p className="text-sm text-sage-600 dark:text-sage-400">
            Signed in with your verified Google account. Sessions expire automatically after
            inactivity.
          </p>
        </div>

        <section className="p-5 rounded-2xl border border-sage-300 dark:border-sage-800 bg-white/85 dark:bg-sage-900 flex items-center justify-between gap-4">
          <div>
            <p className="font-semibold text-sm">Google Account Connected</p>
            <p className="text-xs text-sage-600 dark:text-sage-400">
              Your workspace is active and isolated to your account.
            </p>
          </div>
          <button
            type="button"
            onClick={handleSignOut}
            className="px-4 py-2 rounded-xl border border-sage-400/60 dark:border-sage-800 text-xs font-semibold hover:bg-sage-200 dark:hover:bg-sage-800"
          >
            Sign Out
          </button>
        </section>

        <details className="p-4 rounded-2xl border border-sage-300 dark:border-sage-800 bg-white/85 dark:bg-sage-900">
          <summary className="cursor-pointer text-sm font-medium">
            Advanced: Self-Hosted Backend URL
          </summary>
          <form onSubmit={handleSaveUrl} className="mt-3 space-y-3">
            <p className="text-xs text-sage-600 dark:text-sage-400">
              Leave as default unless pointing to your own self-hosted backend.
            </p>
            <input
              value={apiUrl}
              onChange={(e) => setApiUrl(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-sage-400/60 dark:border-sage-800 bg-white dark:bg-sage-950 text-sm"
            />
            <div className="flex gap-2">
              <button
                type="submit"
                className="px-3 py-1.5 rounded-lg border border-sage-400/60 dark:border-sage-800 text-sm hover:bg-sage-200 dark:hover:bg-sage-800"
              >
                Save URL
              </button>
              <button
                type="button"
                onClick={handleResetUrl}
                className="px-3 py-1.5 rounded-lg border border-sage-400/60 dark:border-sage-800 text-sm text-sage-600 dark:text-sage-400 hover:bg-sage-200 dark:hover:bg-sage-800"
              >
                Reset to Default
              </button>
            </div>
          </form>
        </details>

        {statusMsg && <p className="text-sm text-sage-900 dark:text-sage-200">{statusMsg}</p>}
      </div>
    );
  }

  return (
    <div className="w-full max-w-[380px] mx-auto space-y-6">
      {googleClientId && (
        <Script
          src="https://accounts.google.com/gsi/client"
          strategy="afterInteractive"
          onLoad={initGoogleButton}
        />
      )}

      <div className="text-center space-y-2">
        <h1 className="text-2xl font-bold tracking-tight">Sign in to API Security Detective</h1>
        <p className="text-xs text-sage-600 dark:text-sage-400">
          {nextPath
            ? "Sign in with your Google account to continue to your workflow step."
            : "Use your verified Google account to scan OpenAPI specs and manage private reports."}
        </p>
      </div>

      <div className="p-6 rounded-2xl border border-sage-300 dark:border-sage-800 bg-white/85 dark:bg-sage-900 shadow-sm space-y-4">
        {googleClientId ? (
          <div className="flex flex-col items-center gap-3">
            <div ref={googleBtnRef} />
            {submitting && (
              <p className="text-xs text-sage-600 dark:text-sage-400">Signing you in...</p>
            )}
          </div>
        ) : (
          <p className="text-xs text-center text-sage-600 dark:text-sage-400">
            Google Sign-In is not configured. Set NEXT_PUBLIC_GOOGLE_CLIENT_ID.
          </p>
        )}

        {errorMsg && <p className="text-xs text-red-600 dark:text-red-400 text-center">{errorMsg}</p>}
      </div>
    </div>
  );
}

export default function SettingsPage() {
  return (
    <Suspense fallback={<p className="text-sm text-sage-600 dark:text-sage-400">Loading...</p>}>
      <SettingsContent />
    </Suspense>
  );
}
