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
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [mode, setMode] = useState<"login" | "register">("login");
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
          if (nextPath) {
            router.push(nextPath);
            return;
          }
          setStatusMsg("Signed in with Google.");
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

  async function handleAuth(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      window.localStorage.setItem("asd_api_url", apiUrl.trim());
      const res =
        mode === "register"
          ? await api.register(email.trim(), password)
          : await api.login(email.trim(), password);
      setSessionToken(res.access_token, res.expires_at ?? null);
      setSignedIn(true);
      setPassword("");
      if (nextPath) {
        router.push(nextPath);
        return;
      }
      setStatusMsg(
        mode === "register" ? "Account created and signed in." : "Signed in successfully."
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Authentication failed.");
    } finally {
      setSubmitting(false);
    }
  }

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

  return (
    <div className="max-w-xl space-y-8">
      {googleClientId && !signedIn && (
        <Script
          src="https://accounts.google.com/gsi/client"
          strategy="afterInteractive"
          onLoad={initGoogleButton}
        />
      )}

      <div>
        <h1 className="text-2xl font-bold">Account &amp; Settings</h1>
        <p className="text-sm text-sage-600 dark:text-sage-400">
          Sign in or register directly from the dashboard. Sessions expire automatically after
          inactivity/timeout, and target test credentials are never stored in browser storage.
        </p>
      </div>

      {nextPath && !signedIn && (
        <div className="p-3 rounded-xl border border-sage-400/60 bg-sage-200/70 dark:bg-sage-900 text-xs">
          Please sign in or create an account to continue to your workflow step.
        </div>
      )}

      <section className="p-5 rounded-xl border border-sage-300 dark:border-sage-800 bg-white/80 dark:bg-sage-900 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="font-semibold">
            {signedIn ? "Authenticated Session" : mode === "login" ? "Sign In" : "Create Account"}
          </h2>
          {signedIn ? (
            <button
              type="button"
              onClick={handleSignOut}
              className="px-3 py-1.5 rounded-lg border border-sage-400/60 dark:border-sage-800 text-xs hover:bg-sage-200 dark:hover:bg-sage-800"
            >
              Sign Out
            </button>
          ) : (
            <button
              type="button"
              onClick={() => setMode((m) => (m === "login" ? "register" : "login"))}
              className="text-xs text-sage-600 dark:text-sage-300 font-semibold underline"
            >
              {mode === "login" ? "Need an account? Register" : "Already registered? Sign In"}
            </button>
          )}
        </div>

        {signedIn ? (
          <p className="text-sm text-sage-900 dark:text-sage-200">
            You are signed in and ready to create assessments.
          </p>
        ) : (
          <div className="space-y-4">
            {googleClientId && (
              <div className="space-y-3">
                <div ref={googleBtnRef} />
                <div className="flex items-center gap-2 text-xs text-sage-600 dark:text-sage-400">
                  <span className="h-px flex-1 bg-sage-300 dark:bg-sage-800" />
                  <span>or continue with email</span>
                  <span className="h-px flex-1 bg-sage-300 dark:bg-sage-800" />
                </div>
              </div>
            )}

            <form onSubmit={handleAuth} className="space-y-3">
              <div>
                <label className="block text-sm font-medium mb-1">Email</label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="w-full px-3 py-2 rounded-lg border border-sage-400/60 dark:border-sage-800 bg-white dark:bg-sage-950 text-sm"
                />
              </div>
              <div>
                <label className="block text-sm font-medium mb-1">Password</label>
                <input
                  type="password"
                  required
                  minLength={8}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="At least 8 characters"
                  className="w-full px-3 py-2 rounded-lg border border-sage-400/60 dark:border-sage-800 bg-white dark:bg-sage-950 text-sm"
                />
              </div>
              <button
                type="submit"
                disabled={submitting}
                className="px-4 py-2 rounded-lg bg-sage-600 text-sage-100 text-sm font-medium hover:bg-sage-500 disabled:opacity-50 transition-colors"
              >
                {submitting
                  ? "Working..."
                  : mode === "register"
                    ? "Register & Sign In"
                    : "Sign In"}
              </button>
            </form>
          </div>
        )}
      </section>

      <details className="p-4 rounded-xl border border-sage-300 dark:border-sage-800 bg-white/80 dark:bg-sage-900">
        <summary className="cursor-pointer text-sm font-medium text-sage-900 dark:text-sage-200">
          Advanced: Self-Hosted Backend URL
        </summary>
        <form onSubmit={handleSaveUrl} className="mt-3 space-y-3">
          <p className="text-xs text-sage-600 dark:text-sage-400">
            Leave as default unless you are pointing the dashboard to your own self-hosted API.
          </p>
          <input
            value={apiUrl}
            onChange={(e) => setApiUrl(e.target.value)}
            className="w-full px-3 py-2 rounded-lg border border-sage-400/60 dark:border-sage-800 bg-white dark:bg-sage-950 text-sm"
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
      {errorMsg && <p className="text-sm text-red-500">{errorMsg}</p>}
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
