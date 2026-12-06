"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { BarChart3, Bell, Briefcase, Compass, Database, Flame, LayoutDashboard, LogOut, Menu, Send, Server, Settings, SlidersHorizontal, Sparkles, UserCheck, X } from "lucide-react";

import { api } from "@/lib/api";
import { APPLICATIONS_CHANGED } from "@/lib/applications";
import { useAuth } from "@/lib/auth";
import type { ApplicationPage } from "@/lib/types";

type NavItem = {
  href: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  badgeKey?: "applications";
};

const MAIN_NAV: NavItem[] = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/matches", label: "Matches", icon: Sparkles },
  { href: "/applications", label: "Applications", icon: Briefcase, badgeKey: "applications" },
  { href: "/jobs", label: "Jobs", icon: Compass },
  { href: "/hiring-now", label: "Hiring now", icon: Flame },
  { href: "/outreach", label: "Outreach", icon: Send },
  { href: "/outcomes", label: "Outcomes", icon: BarChart3 },
  { href: "/following", label: "Following", icon: Bell },
];

const CANDIDATE_NAV: NavItem[] = [
  { href: "/profile", label: "Profile & Facts", icon: UserCheck },
  { href: "/preferences", label: "Preferences", icon: SlidersHorizontal },
  { href: "/settings", label: "Settings", icon: Settings },
];

const ADMIN_NAV: NavItem[] = [
  { href: "/sources", label: "Sources", icon: Database },
  { href: "/system", label: "System", icon: Server },
];

const PARENT: Record<string, string> = { "/resumes": "/profile", "/prep": "/applications" };

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { user, logout } = useAuth();
  const [waiting, setWaiting] = useState(0);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    const refresh = () =>
      api<ApplicationPage>("/applications", { query: { group: "needs_action" } })
        .then((p) => setWaiting(p.counts.needs_action ?? 0))
        .catch(() => undefined);
    void refresh();
    window.addEventListener(APPLICATIONS_CHANGED, refresh);
    return () => window.removeEventListener(APPLICATIONS_CHANGED, refresh);
  }, [pathname]);

  const activeHref = PARENT[pathname] ?? pathname;
  const pageLabel = pathname.split("/")[1] ?? "";

  const renderNavGroup = (title: string, items: NavItem[]) => (
    <div className="flex flex-col gap-1">
      <span className="px-3 text-[11px] font-semibold uppercase tracking-wider text-zinc-400 dark:text-zinc-500">
        {title}
      </span>
      {items.map((item) => {
        const Icon = item.icon;
        const isActive = activeHref.startsWith(item.href);
        const count = item.badgeKey === "applications" ? waiting : 0;
        return (
          <Link
            key={item.href}
            href={item.href}
            onClick={() => setMobileOpen(false)}
            className={`group flex items-center justify-between rounded-xl px-3 py-2 text-sm font-medium transition-all duration-150 ${
              isActive
                ? "bg-zinc-900 text-white shadow-xs dark:bg-white dark:text-zinc-900"
                : "text-zinc-600 hover:bg-zinc-100 hover:text-zinc-900 dark:text-zinc-400 dark:hover:bg-zinc-800/70 dark:hover:text-zinc-100"
            }`}
          >
            <div className="flex items-center gap-2.5">
              <Icon className={`size-4 transition-colors ${isActive ? "text-white dark:text-zinc-900" : "text-zinc-400 group-hover:text-zinc-700 dark:text-zinc-500 dark:group-hover:text-zinc-300"}`} />
              <span>{item.label}</span>
            </div>
            {count > 0 && (
              <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${
                isActive
                  ? "bg-white/20 text-white dark:bg-zinc-900/20 dark:text-zinc-900"
                  : "bg-amber-500/10 text-amber-600 border border-amber-500/20 dark:text-amber-400"
              }`}>
                {count}
              </span>
            )}
          </Link>
        );
      })}
    </div>
  );

  return (
    <div className="flex min-h-screen bg-zinc-50/50 dark:bg-zinc-950">
      {/* Mobile Backdrop */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/50 backdrop-blur-xs lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-64 flex-col border-r border-zinc-200/80 bg-white px-4 py-5 transition-transform duration-200 dark:border-zinc-800/80 dark:bg-zinc-900 lg:sticky lg:top-0 lg:h-screen lg:translate-x-0 ${
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        {/* Brand */}
        <div className="mb-8 flex items-center justify-between px-2">
          <Link href="/dashboard" className="flex items-center gap-2.5">
            <div className="flex size-8 items-center justify-center rounded-xl bg-zinc-900 text-white font-bold text-sm tracking-tight dark:bg-white dark:text-zinc-950">
              FI
            </div>
            <span className="font-semibold tracking-tight text-zinc-900 dark:text-white">FindIntern</span>
          </Link>
          <button
            onClick={() => setMobileOpen(false)}
            aria-label="Close menu"
            className="rounded-lg p-1 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-600 lg:hidden dark:hover:bg-zinc-800"
          >
            <X className="size-5" />
          </button>
        </div>

        {/* Navigation list */}
        <div className="flex flex-1 flex-col gap-6 overflow-y-auto">
          {renderNavGroup("Job search", MAIN_NAV)}
          {renderNavGroup("Your setup", CANDIDATE_NAV)}
          {user?.is_admin && renderNavGroup("Administration", ADMIN_NAV)}
        </div>

        {/* Footer profile */}
        <div className="mt-auto border-t border-zinc-100 pt-4 dark:border-zinc-800/80">
          <div className="flex items-center justify-between rounded-xl px-2 py-1.5">
            <div className="flex min-w-0 items-center gap-2.5">
              <div className="flex size-7 shrink-0 items-center justify-center rounded-full bg-zinc-100 font-semibold text-xs text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300">
                {user?.email?.charAt(0).toUpperCase() ?? "U"}
              </div>
              <div className="truncate text-xs font-medium text-zinc-600 dark:text-zinc-400">
                {user?.email}
              </div>
            </div>
            <button
              onClick={logout}
              title="Log out"
              aria-label="Log out"
              className="rounded-lg p-1.5 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-900 dark:hover:bg-zinc-800 dark:hover:text-white"
            >
              <LogOut className="size-4" />
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex flex-1 flex-col min-w-0">
        {/* Top Header */}
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-zinc-200/60 bg-white/80 px-4 backdrop-blur-md dark:border-zinc-800/60 dark:bg-zinc-950/80 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              aria-label="Open menu"
              className="rounded-lg p-1.5 text-zinc-600 hover:bg-zinc-100 dark:text-zinc-400 dark:hover:bg-zinc-800 lg:hidden"
            >
              <Menu className="size-5" />
            </button>
            <div className="flex items-center gap-1.5 text-xs">
              <span className="hidden text-zinc-400 dark:text-zinc-500 font-normal sm:inline">FindIntern</span>
              <span className="hidden text-zinc-300 dark:text-zinc-600 sm:inline">/</span>
              <span className="font-semibold text-zinc-900 capitalize dark:text-white">
                {pageLabel.replace("-", " ") || "Dashboard"}
              </span>
            </div>
          </div>
          {waiting > 0 && (
            <Link
              href="/applications"
              className="inline-flex items-center gap-2 rounded-full border whitespace-nowrap border-amber-500/20 bg-amber-500/10 px-3 py-1 text-xs font-medium text-amber-700 dark:text-amber-300 hover:bg-amber-500/20 transition"
            >
              <span className="size-1.5 rounded-full bg-amber-500 animate-pulse" />
              <span>{waiting} waiting for you</span>
            </Link>
          )}
        </header>

        {/* Page Content */}
        <main className="flex-1 px-4 py-8 sm:px-8 max-w-6xl w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
