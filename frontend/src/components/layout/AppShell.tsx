"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Bell,
  Briefcase,
  FileCheck2,
  FileText,
  FolderKanban,
  LayoutDashboard,
  Mail,
  MailCheck,
  Menu,
  Settings,
  ShieldCheck,
  Sparkles,
  UserCheck,
  X,
} from "lucide-react";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";
import { Badge } from "@/components/ui/primitives";

const NAV_ITEMS = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard },
  { href: "/master-resume", label: "Master Resume", icon: FileText },
  { href: "/optimize", label: "Optimize Resume", icon: Sparkles },
  { href: "/jobs", label: "My Jobs / Workspaces", icon: Briefcase },
  { href: "/resumes", label: "Resume Library", icon: FolderKanban },
  { href: "/ats-analyzer", label: "ATS Analyzer", icon: FileCheck2 },
  { href: "/cold-email", label: "AI Cold Email Outreach", icon: Mail },
  { href: "/cold-email/profile", label: "Master Email Profile", icon: UserCheck },
  { href: "/cold-email/history", label: "Email History", icon: MailCheck },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [aiStatus, setAiStatus] = useState<{ provider: string; ollamaConnected: boolean }>({
    provider: "local",
    ollamaConnected: false,
  });

  useEffect(() => {
    api
      .getSettings()
      .then((s) => {
        setAiStatus({
          provider: s.provider,
          ollamaConnected: Boolean(s.ollama_status?.connected),
        });
      })
      .catch(() => {});
  }, [pathname]);

  const activeLabel = NAV_ITEMS.find((n) => n.href === pathname)?.label || "AI Resume Studio";

  return (
    <div className="flex min-h-screen bg-[#f8fafc] text-slate-900">
      {/* Sidebar Desktop */}
      <aside className="hidden w-64 shrink-0 border-r border-slate-200 bg-white lg:flex lg:flex-col">
        <div className="flex h-16 items-center gap-2.5 border-b border-slate-100 px-5">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#1e3a5f] text-white font-bold text-sm">
            AI
          </div>
          <div>
            <div className="text-sm font-bold tracking-tight text-slate-900">AI Resume Studio</div>
            <div className="text-[11px] text-slate-500">Local Optimization Suite</div>
          </div>
        </div>

        <nav className="flex-1 space-y-1 p-3">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors",
                  active
                    ? "bg-[#1e3a5f] text-white shadow-xs"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                )}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="border-t border-slate-100 p-4">
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
            <div className="flex items-center gap-1.5 font-semibold text-slate-800">
              <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" />
              <span>Local-First Privacy</span>
            </div>
            <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
              Resumes and SQLite data stay on your machine. No fabricated facts allowed.
            </p>
          </div>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-slate-900/40" onClick={() => setMobileOpen(false)} />
          <aside className="relative z-10 flex w-64 flex-col bg-white shadow-xl">
            <div className="flex h-16 items-center justify-between border-b border-slate-100 px-5">
              <span className="font-bold text-slate-900">AI Resume Studio</span>
              <button onClick={() => setMobileOpen(false)}>
                <X className="h-5 w-5 text-slate-500" />
              </button>
            </div>
            <nav className="flex-1 space-y-1 p-3">
              {NAV_ITEMS.map((item) => {
                const Icon = item.icon;
                const active = pathname === item.href;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    onClick={() => setMobileOpen(false)}
                    className={cn(
                      "flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium",
                      active ? "bg-[#1e3a5f] text-white" : "text-slate-600 hover:bg-slate-100"
                    )}
                  >
                    <Icon className="h-4 w-4" />
                    <span>{item.label}</span>
                  </Link>
                );
              })}
            </nav>
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex flex-1 flex-col min-w-0">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-slate-200 bg-white/95 px-4 backdrop-blur sm:px-6">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="rounded-lg p-1.5 text-slate-600 hover:bg-slate-100 lg:hidden"
              aria-label="Open navigation"
            >
              <Menu className="h-5 w-5" />
            </button>
            <h1 className="text-lg font-semibold text-slate-900">{activeLabel}</h1>
          </div>

          <div className="flex items-center gap-3">
            <Badge variant={aiStatus.ollamaConnected ? "success" : "navy"}>
              <span
                className={cn(
                  "h-1.5 w-1.5 rounded-full",
                  aiStatus.ollamaConnected ? "bg-emerald-500" : "bg-[#1e3a5f]"
                )}
              />
              {aiStatus.provider === "ollama"
                ? aiStatus.ollamaConnected
                  ? "Ollama Connected"
                  : "Local Engine Ready (Ollama Offline)"
                : aiStatus.provider === "openai"
                  ? "OpenAI Configured"
                  : "Local Smart Engine"}
            </Badge>

            <div className="relative">
              <button
                onClick={() => setNotifOpen((v) => !v)}
                className="relative rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-50"
                aria-label="Notifications"
              >
                <Bell className="h-4 w-4" />
                <span className="absolute right-1.5 top-1.5 h-1.5 w-1.5 rounded-full bg-[#1e3a5f]" />
              </button>
              {notifOpen && (
                <div className="absolute right-0 mt-2 w-72 rounded-xl border border-slate-200 bg-white p-3 shadow-lg z-40">
                  <div className="text-xs font-semibold text-slate-900 mb-2">System Status</div>
                  <div className="space-y-2 text-xs text-slate-600">
                    <div className="rounded-lg bg-slate-50 p-2">
                      Master Resume remains locked as source of truth during job optimization.
                    </div>
                    <div className="rounded-lg bg-slate-50 p-2">
                      {aiStatus.ollamaConnected
                        ? "Local Ollama LLM service detected and ready."
                        : "Running with deterministic Local Smart Engine. Configure Ollama in Settings for local LLM rewriting."}
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 max-w-[1440px] w-full mx-auto">{children}</main>
      </div>
    </div>
  );
}
