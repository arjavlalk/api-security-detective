import type { Metadata } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import React from "react";
import { AppShell } from "@/components/AppShell";
import "./globals.css";

const inter = Inter({ subsets: ["latin"], variable: "--font-sans" });
const mono = JetBrains_Mono({ subsets: ["latin"], variable: "--font-mono" });

export const metadata: Metadata = {
  metadataBase: new URL("https://api-security-detective.vercel.app"),
  title: "API Security Detective",
  description: "Inspect OpenAPI specs, find security gaps, and export clear reports.",
  openGraph: {
    title: "API Security Detective",
    description: "Inspect OpenAPI specs, find security gaps, and export clear reports.",
    images: [{ url: "/logo-dark.png", width: 1024, height: 1024, alt: "API Security Detective" }],
  },
  twitter: {
    card: "summary",
    title: "API Security Detective",
    description: "Inspect OpenAPI specs, find security gaps, and export clear reports.",
    images: ["/logo-dark.png"],
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${inter.variable} ${mono.variable}`}>
      <body className="font-sans">
        <AppShell>{children}</AppShell>
      </body>
    </html>
  );
}
