"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  FileText,
  FolderKanban,
  LayoutDashboard,
  Moon,
  PlusCircle,
  Route,
  Settings,
  ShieldAlert,
  ShieldCheck,
  Sun,
} from "lucide-react";

const NAV_ITEMS = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/assessments", label: "Assessments", icon: FolderKanban },
  { href: "/assessments/new", label: "New Assessment", icon: PlusCircle },
  { href: "/endpoints", label: "Endpoint Explorer", icon: Route },
  { href: "/findings", label: "Findings", icon: ShieldAlert },
  { href: "/authorization-matrix", label: "Authorization Matrix", icon: ShieldCheck },
  { href: "/reports", label: "Reports", icon: FileText },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [dark, setDark] = useState(true);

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
      <aside className="w-full md:w-64 border-b md:border-b-0 md:border-r border-lyra-400/50 dark:border-lyra-800 bg-white/80 dark:bg-lyra-900 p-4 flex flex-col justify-between">
        <div>
          <div className="flex items-center justify-between mb-6 px-2">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-lyra-800 dark:text-lyra-200">
                API Security Detective
              </p>
              <p className="text-xs text-lyra-600 dark:text-lyra-400">Open-Source Platform</p>
            </div>
            <button
              type="button"
              onClick={() => setDark((d) => !d)}
              aria-label="Toggle theme"
              className="p-2 rounded-lg border border-lyra-400/60 dark:border-lyra-800 text-lyra-800 dark:text-lyra-200 hover:bg-lyra-200/60 dark:hover:bg-lyra-800"
            >
              {dark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>
          </div>
          <nav className="space-y-1">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active = pathname === item.href;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
                    active
                      ? "bg-lyra-800 text-lyra-200 dark:bg-lyra-800 dark:text-lyra-200"
                      : "text-lyra-800/80 dark:text-lyra-400 hover:bg-lyra-200/70 dark:hover:bg-lyra-800/60 hover:text-lyra-950 dark:hover:text-lyra-200"
                  }`}
                >
                  <Icon className="w-4 h-4 shrink-0" />
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </nav>
        </div>
        <div className="hidden md:block px-2 pt-4 border-t border-lyra-400/40 dark:border-lyra-800 text-xs text-lyra-600 dark:text-lyra-400">
          Evidence-first analysis &middot; v0.1.0
        </div>
      </aside>
      <main className="flex-1 p-6 md:p-8 max-w-6xl w-full mx-auto">{children}</main>
    </div>
  );
}
