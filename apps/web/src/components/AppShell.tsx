"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Menu, Moon, Sun, X } from "lucide-react";
import { hasSessionToken } from "@/lib/api";

const WORKFLOW_STEPS = [
  { step: 1, href: "/", label: "Overview", hint: "Summary & health" },
  { step: 2, href: "/settings", label: "Account", hint: "Sign in or manage" },
  { step: 3, href: "/assessments/new", label: "New Scan", hint: "Upload OpenAPI spec" },
  { step: 4, href: "/assessments", label: "Assessments", hint: "Your saved scans" },
  { step: 5, href: "/endpoints", label: "Endpoints", hint: "Discovered routes" },
  { step: 6, href: "/findings", label: "Findings", hint: "Security issues" },
  { step: 7, href: "/authorization-matrix", label: "Access Matrix", hint: "Role permissions" },
  { step: 8, href: "/reports", label: "Reports", hint: "Download & preview" },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [dark, setDark] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [isAuthPageClean, setIsAuthPageClean] = useState(false);

  useEffect(() => {
    const root = document.documentElement;
    if (dark) {
      root.classList.add("dark");
    } else {
      root.classList.remove("dark");
    }
  }, [dark]);

  useEffect(() => {
    setMobileOpen(false);
    const authed = hasSessionToken();
    setIsAuthPageClean(!authed || pathname === "/settings" && !authed);
  }, [pathname]);

  function handleStepClick(e: React.MouseEvent, href: string) {
    if (href !== "/" && href !== "/settings" && !hasSessionToken()) {
      e.preventDefault();
      router.push(`/settings?next=${encodeURIComponent(href)}`);
    }
  }

  if (isAuthPageClean) {
    return (
      <div className="min-h-screen flex flex-col">
        <header className="px-6 py-4 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2.5 font-bold text-sm">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/logo.png" alt="API Security Detective" className="w-7 h-7 object-contain" />
            <span>API Security Detective</span>
          </Link>
          <button
            type="button"
            onClick={() => setDark((d) => !d)}
            aria-label="Toggle theme"
            className="p-2 rounded-lg border border-sage-400/60 dark:border-sage-800 text-sage-900 dark:text-sage-100 hover:bg-sage-200 dark:hover:bg-sage-800"
          >
            {dark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
          </button>
        </header>
        <main className="flex-1 flex items-center justify-center p-4">{children}</main>
        <footer className="py-5 text-center text-xs text-sage-600 dark:text-sage-400">
          API Security Detective &middot; Open-Source MIT
        </footer>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex flex-col md:flex-row">
      {/* Mobile top bar */}
      <header className="md:hidden flex items-center justify-between px-4 py-3 border-b border-sage-300 dark:border-sage-800 bg-sage-200 dark:bg-sage-900">
        <Link href="/" className="flex items-center gap-2 font-bold text-sm">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/logo.png" alt="API Security Detective" className="w-6 h-6 object-contain" />
          <span>API Security Detective</span>
        </Link>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setDark((d) => !d)}
            aria-label="Toggle theme"
            className="p-2 rounded-lg border border-sage-400/60 dark:border-sage-800"
          >
            {dark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
          </button>
          <button
            type="button"
            onClick={() => setMobileOpen((o) => !o)}
            aria-label="Toggle navigation"
            className="p-2 rounded-lg border border-sage-400/60 dark:border-sage-800"
          >
            {mobileOpen ? <X className="w-4 h-4" /> : <Menu className="w-4 h-4" />}
          </button>
        </div>
      </header>

      {/* Guided workflow sidebar */}
      <aside
        className={`${
          mobileOpen ? "block" : "hidden"
        } md:flex w-full md:w-72 border-b md:border-b-0 md:border-r border-sage-300 dark:border-sage-800 bg-sage-200 dark:bg-sage-900 p-5 flex-col justify-between shrink-0`}
      >
        <div>
          <div className="hidden md:flex items-center justify-between mb-6 pb-4 border-b border-sage-300 dark:border-sage-800">
            <Link href="/" className="flex items-center gap-2.5">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src="/logo.png" alt="API Security Detective" className="w-8 h-8 object-contain" />
              <div>
                <p className="text-sm font-bold leading-tight">API Security</p>
                <p className="text-xs text-sage-600 dark:text-sage-400">Detective</p>
              </div>
            </Link>
            <button
              type="button"
              onClick={() => setDark((d) => !d)}
              aria-label="Toggle theme"
              className="p-2 rounded-lg border border-sage-400/60 dark:border-sage-800 text-sage-900 dark:text-sage-100 hover:bg-sage-300/60 dark:hover:bg-sage-800"
            >
              {dark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>
          </div>
          <ol className="space-y-1">
            {WORKFLOW_STEPS.map((item) => {
              const active =
                pathname === item.href ||
                (item.href !== "/" && pathname.startsWith(item.href + "/"));
              return (
                <li key={item.href}>
                  <Link
                    href={item.href}
                    onClick={(e) => handleStepClick(e, item.href)}
                    className={`flex items-center gap-3 px-3 py-2.5 rounded-xl transition-colors ${
                      active
                        ? "bg-sage-600 text-sage-100 shadow-sm"
                        : "text-sage-900/85 dark:text-sage-200 hover:bg-sage-300/60 dark:hover:bg-sage-800/70"
                    }`}
                  >
                    <span
                      className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-semibold shrink-0 ${
                        active
                          ? "bg-sage-100 text-sage-900"
                          : "border border-sage-500/50 dark:border-sage-400/40 text-sage-900 dark:text-sage-200"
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
          Open-source OpenAPI analyzer
        </div>
      </aside>

      <main className="flex-1 p-5 sm:p-8 md:p-10 max-w-4xl w-full mx-auto">{children}</main>
    </div>
  );
}
