"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";

import { api } from "@/lib/api";
import type { ApplicationPage } from "@/lib/types";

import { useAuth } from "@/lib/auth";

const NAV = [
  { href: "/dashboard", label: "Dashboard" },
  { href: "/matches", label: "Matches" },
  { href: "/applications", label: "Applications" },
  { href: "/jobs", label: "Jobs" },
  { href: "/profile", label: "Profile" },
  { href: "/preferences", label: "Preferences" },
  { href: "/settings", label: "Settings" },
];
const ADMIN_NAV = [
  { href: "/sources", label: "Sources" },
  { href: "/system", label: "System" },
];
// Pages reached from another page still highlight their parent in the nav.
const PARENT: Record<string, string> = { "/resumes": "/profile" };

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { user, logout } = useAuth();
  const [waiting, setWaiting] = useState(0);

  useEffect(() => {
    api<ApplicationPage>("/applications", { query: { group: "needs_action" } })
      .then((p) => setWaiting(p.counts.needs_action ?? 0))
      .catch(() => undefined);
  }, [pathname]);
  return (
    <div className="flex flex-1 flex-col bg-zinc-50 dark:bg-black">
      <header className="border-b border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-950">
        <div className="mx-auto flex max-w-6xl items-center gap-4 px-4 py-3">
          <Link href="/dashboard" className="font-semibold">FindIntern</Link>
          <nav className="flex flex-1 gap-1 overflow-x-auto text-sm">
            {[...NAV, ...(user?.is_admin ? ADMIN_NAV : [])].map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className={`rounded-md px-2.5 py-1.5 whitespace-nowrap ${
                  (PARENT[pathname] ?? pathname).startsWith(item.href)
                    ? "bg-zinc-100 font-medium dark:bg-zinc-800"
                    : "text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-white"
                }`}
              >
                {item.label}
                {item.href === "/applications" && waiting > 0 && (
                  <span className="ml-1.5 rounded-full bg-amber-500 px-1.5 text-xs font-semibold text-white">{waiting}</span>
                )}
              </Link>
            ))}
          </nav>
          <div className="hidden max-w-48 truncate text-sm text-zinc-500 2xl:block">{user?.email}</div>
          <button onClick={logout} className="text-sm text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-white">
            Log out
          </button>
        </div>
      </header>
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8">{children}</main>
    </div>
  );
}
