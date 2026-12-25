"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Moon, Sun } from "lucide-react";
import { hasSessionToken } from "@/lib/api";

const WORKFLOW_STEPS = [
  { step: 1, href: "/", label: "Overview", hint: "Posture & totals" },
  { step: 2, href: "/settings", label: "Account", hint: "Sign in or register" },
  { step: 3, href: "/assessments/new", label: "New Assessment", hint: "Import OpenAPI spec" },
  { step: 4, href: "/assessments", label: "Assessments", hint: "Saved workspaces" },
  { step: 5, href: "/endpoints", label: "Endpoints", hint: "Discovered routes" },
  { step: 6, href: "/findings", label: "Findings", hint: "Rules ASD001–ASD010" },
  { step: 7, href: "/authorization-matrix", label: "Auth Matrix", hint: "Identity policies" },
  { step: 8, href: "/reports", label: "Export Report", hint: "JSON & HTML output" },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [dark, setDark] = useState(false);

  useEffect(() => {
    const root = document.documentElement;
    if (dark) {
      root.classList.add("dark");
    } else {
      root.classList.remove("dark");
    }
  }, [dark]);

  return (
    <div className="min-h-screen flex flex-col md:flex-row">
      <aside className="w-full md:w-72 border-b md:border-b-0 md:border-r border-sage-300 dark:border-sage-800 bg-sage-200 dark:bg-sage-900 p-5 flex flex-col justify-between">
        <div>
          <div className="flex items-center justify-between mb-6 pb-4 border-b border-sage-300 dark:border-sage-800">
            <div>
              <p className="text-xs font-bold uppercase tracking-wider text-sage-600 dark:text-sage-300">
                API Security Detective
              </p>
              <p className="text-xs text-sage-600/80 dark:text-sage-400">Guided Security Workflow</p>
            </div>
            <button
              type="button"
              onClick={() => setDark((d) => !d)}
              aria-label="Toggle theme"
              className="p-2 rounded-lg border border-sage-400/60 dark:border-sage-800 text-sage-900 dark:text-sage-100 hover:bg-sage-300/60 dark:hover:bg-sage-800"
            >
              {dark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>
          </div>
          <ol className="space-y-1.5">
            {WORKFLOW_STEPS.map((item) => {
              const active =
                pathname === item.href ||
                (item.href !== "/" && pathname.startsWith(item.href + "/"));
              return (
                <li key={item.href}>
                  <Link
                    href={item.href}
                    onClick={(e) => {
                      if (item.href !== "/" && item.href !== "/settings" && !hasSessionToken()) {
                        e.preventDefault();
                        router.push(`/settings?next=${encodeURIComponent(item.href)}`);
                      }
                    }}
                    className={`flex items-center gap-3 px-3 py-2.5 rounded-xl transition-colors ${
                      active
                        ? "bg-sage-600 text-sage-100 shadow-sm"
                        : "text-sage-900/85 dark:text-sage-200 hover:bg-sage-300/60 dark:hover:bg-sage-800/70"
                    }`}
                  >
                    <span
                      className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold shrink-0 ${
                        active
                          ? "bg-sage-100 text-sage-900"
                          : "border border-sage-600/50 dark:border-sage-400/50 text-sage-900 dark:text-sage-200"
                      }`}
                    >
                      {item.step}
                    </span>
                    <div className="min-w-0">
                      <p className="text-sm font-semibold leading-tight truncate">{item.label}</p>
                      <p
                        className={`text-xs truncate ${
                          active ? "text-sage-100/85" : "text-sage-600 dark:text-sage-400"
                        }`}
                      >
                        {item.hint}
                      </p>
                    </div>
                  </Link>
                </li>
              );
            })}
          </ol>
        </div>
        <div className="hidden md:block pt-4 border-t border-sage-300 dark:border-sage-800 text-xs text-sage-600 dark:text-sage-400">
          Evidence-first analysis &middot; v0.1.0
        </div>
      </aside>
      <main className="flex-1 p-6 md:p-10 max-w-4xl w-full mx-auto">{children}</main>
    </div>
  );
}
