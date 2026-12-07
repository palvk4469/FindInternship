"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ViewTransition, useEffect, useLayoutEffect, useRef, useState } from "react";
import {
  Activity,
  BarChart3,
  Bell,
  Briefcase,
  Code2,
  Compass,
  Database,
  Flame,
  Heart,
  LayoutDashboard,
  LogOut,
  MoreHorizontal,
  Send,
  Server,
  Settings,
  SlidersHorizontal,
  Sparkles,
  Handshake,
  Star,
  UserCheck,
  X,
} from "lucide-react";

import { cx } from "@/components/ui";
import { ThemeToggle } from "@/components/theme-toggle";
import { api } from "@/lib/api";
import { FeedbackPrompt } from "@/components/features/feedback-prompt";
import { SetupNudge } from "@/components/features/setup-nudge";
import { APPLICATIONS_CHANGED } from "@/lib/applications";
import { useAuth } from "@/lib/auth";
import { REPO_URL } from "@/lib/site";
import type { ApplicationPage } from "@/lib/types";

type NavItem = {
  href: string;
  label: string;
  icon: React.ComponentType<{ className?: string; strokeWidth?: number }>;
  /** The colour of the icon's tile, like the rows in iOS Settings. */
  tile: string;
  badgeKey?: "applications";
};

const MAIN_NAV: NavItem[] = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard, tile: "bg-[#007aff]" },
  { href: "/matches", label: "Matches", icon: Sparkles, tile: "bg-[#af52de]" },
  { href: "/applications", label: "Applications", icon: Briefcase, tile: "bg-[#34c759]", badgeKey: "applications" },
  { href: "/jobs", label: "Jobs", icon: Compass, tile: "bg-[#5ac8fa]" },
  { href: "/hiring-now", label: "Hiring now", icon: Flame, tile: "bg-[#ff9500]" },
  { href: "/outreach", label: "Outreach", icon: Send, tile: "bg-[#5856d6]" },
  { href: "/referrals", label: "Referrals", icon: Handshake, tile: "bg-[#32ade6]" },
  { href: "/practice", label: "Practice", icon: Code2, tile: "bg-[#00c7be]" },
  { href: "/outcomes", label: "Outcomes", icon: BarChart3, tile: "bg-[#ff2d55]" },
  { href: "/following", label: "Following", icon: Bell, tile: "bg-[#ff3b30]" },
];

const CANDIDATE_NAV: NavItem[] = [
  { href: "/profile", label: "Profile & Facts", icon: UserCheck, tile: "bg-[#30b0c7]" },
  { href: "/preferences", label: "Preferences", icon: SlidersHorizontal, tile: "bg-[#8e8e93]" },
  { href: "/settings", label: "Settings", icon: Settings, tile: "bg-[#636366]" },
  { href: "/reviews", label: "Reviews", icon: Star, tile: "bg-[#ff9500]" },
  { href: "/support", label: "Support", icon: Heart, tile: "bg-[#ff2d55]" },
];

const ADMIN_NAV: NavItem[] = [
  { href: "/insights", label: "Insights", icon: Activity, tile: "bg-[#5856d6]" },
  { href: "/sources", label: "Sources", icon: Database, tile: "bg-[#a2845e]" },
  { href: "/system", label: "System", icon: Server, tile: "bg-[#48484a]" },
];

// The tab bar on phones: the four places students go most, plus "More" for the rest.
const TABS: NavItem[] = [MAIN_NAV[0], MAIN_NAV[1], MAIN_NAV[2], MAIN_NAV[5]];

const PARENT: Record<string, string> = { "/resumes": "/profile", "/prep": "/applications" };

const TITLES: Record<string, string> = Object.fromEntries(
  [...MAIN_NAV, ...CANDIDATE_NAV, ...ADMIN_NAV].map((n) => [n.href, n.label]),
);

/** A highlight that springs to whichever child of `container` is marked data-active. */
function useActiveIndicator(container: React.RefObject<HTMLElement | null>, key: string, axis: "y" | "x") {
  const [box, setBox] = useState<{ pos: number; size: number } | null>(null);
  useLayoutEffect(() => {
    const measure = () => {
      const el = container.current?.querySelector<HTMLElement>("[data-active=true]");
      if (!el) return setBox(null);
      setBox(axis === "y" ? { pos: el.offsetTop, size: el.offsetHeight } : { pos: el.offsetLeft, size: el.offsetWidth });
    };
    measure();
    window.addEventListener("resize", measure);
    return () => window.removeEventListener("resize", measure);
  }, [container, key, axis]);
  return box;
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { user, logout } = useAuth();
  const [waiting, setWaiting] = useState(0);
  const [sheetOpen, setSheetOpen] = useState(false);
  const [showStarCard, setShowStarCard] = useState(false);

  useEffect(() => {
    try {
      if (window.localStorage.getItem("fi_sidebar_star_done") !== "1") {
        queueMicrotask(() => setShowStarCard(true));
      }
    } catch {
      // Ignore storage errors.
    }
  }, []);

  function dismissStarCard() {
    setShowStarCard(false);
    try {
      window.localStorage.setItem("fi_sidebar_star_done", "1");
    } catch {
      // Ignore storage errors.
    }
  }
  // Like an iOS large title: the bar shows the page's name once its big heading scrolls away.
  const [scrolled, setScrolled] = useState(false);
  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 64);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);
  const navRef = useRef<HTMLDivElement>(null);
  const tabsRef = useRef<HTMLDivElement>(null);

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
  const isActive = (href: string) => activeHref === href || activeHref.startsWith(`${href}/`);
  const title = TITLES[`/${pathname.split("/")[1] ?? ""}`] ?? (pathname.split("/")[1] ?? "").replace("-", " ");
  const indicator = useActiveIndicator(navRef, `${activeHref}:${user?.is_admin}`, "y");
  const tabIndicator = useActiveIndicator(tabsRef, activeHref, "x");
  const tabActive = TABS.some((t) => isActive(t.href));

  const navLink = (item: NavItem, onPick?: () => void) => {
    const Icon = item.icon;
    const active = isActive(item.href);
    const count = item.badgeKey === "applications" ? waiting : 0;
    return (
      <Link
        key={item.href}
        href={item.href}
        onClick={onPick}
        data-active={active}
        className={cx(
          "group relative z-10 flex items-center justify-between rounded-[12px] px-2 py-[7px] text-[15px] transition-colors duration-300",
          active ? "font-semibold text-label" : "text-zinc-700 hover:bg-fill dark:text-zinc-300",
          active && onPick && "bg-fill-strong",
        )}
      >
        <span className="flex items-center gap-3">
          <span className={cx("flex size-[26px] items-center justify-center rounded-[7px] text-white shadow-[inset_0_1px_0_rgb(255_255_255/0.25)]", item.tile)}>
            <Icon className="size-[15px]" strokeWidth={2.2} />
          </span>
          {item.label}
        </span>
        {count > 0 && (
          <span className="min-w-5 rounded-full bg-red-500 px-1.5 text-center text-[12px] leading-5 font-semibold text-white tabular-nums">
            {count}
          </span>
        )}
      </Link>
    );
  };

  const navGroup = (heading: string, items: NavItem[], onPick?: () => void) => (
    <div className="flex flex-col gap-0.5">
      <span className="px-2 pb-1 text-[12px] font-semibold text-label-3">{heading}</span>
      {items.map((item) => navLink(item, onPick))}
    </div>
  );

  const account = (
    <div className="flex items-center justify-between gap-2 rounded-2xl bg-fill px-2.5 py-2">
      <div className="flex min-w-0 items-center gap-2.5">
        <div className="flex size-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-b from-[#a1a1a6] to-[#6e6e73] text-[13px] font-semibold text-white">
          {user?.email?.charAt(0).toUpperCase() ?? "U"}
        </div>
        <div className="truncate text-[13px] font-medium text-label-2">{user?.email}</div>
      </div>
      <button onClick={logout} title="Log out" aria-label="Log out" className="pressable rounded-full p-2 text-label-3 hover:bg-fill-strong hover:text-label">
        <LogOut className="size-4" />
      </button>
    </div>
  );

  return (
    <div className="flex min-h-screen">
      {/* Sidebar (tablet and up): a floating pane of glass. */}
      <aside className="sticky top-0 hidden h-screen w-[288px] shrink-0 p-3 lg:block">
        <div className="glass flex h-full flex-col rounded-[28px] border px-3 py-4">
          <Link href="/dashboard" className="mb-5 flex items-center gap-2.5 px-2">
            <span className="flex size-8 items-center justify-center rounded-[9px] bg-gradient-to-b from-[#3d9bff] to-[#0062e6] text-[12px] font-bold text-white shadow-[inset_0_1px_0_rgb(255_255_255/0.35),0_2px_6px_rgb(0_98_230/0.35)]">
              FI
            </span>
            <span className="text-[17px] font-semibold text-label">FindIntern</span>
          </Link>

          <div ref={navRef} className="relative flex flex-1 flex-col gap-5 overflow-y-auto pb-2">
            {indicator && (
              <span
                aria-hidden
                className="absolute inset-x-0 z-0 rounded-[12px] bg-white/80 shadow-[inset_0_1px_0_rgb(255_255_255/0.9),0_1px_3px_rgb(0_0_0/0.08),0_4px_12px_-4px_rgb(0_0_0/0.1)] transition-[transform,height] duration-500 ease-[var(--ease-spring)] dark:bg-white/[0.12] dark:shadow-[inset_0_1px_0_rgb(255_255_255/0.12)]"
                style={{ transform: `translateY(${indicator.pos}px)`, height: indicator.size, top: 0 }}
              />
            )}
            {navGroup("Job search", MAIN_NAV)}
            {navGroup("Your setup", CANDIDATE_NAV)}
            {user?.is_admin && navGroup("Administration", ADMIN_NAV)}
          </div>
          {showStarCard && (
            <div className="mb-2.5 flex items-center justify-between gap-2 rounded-2xl border border-amber-500/20 bg-amber-500/10 px-3 py-2 text-xs">
              <a
                href={REPO_URL}
                target="_blank"
                rel="noreferrer"
                onClick={dismissStarCard}
                className="flex min-w-0 flex-1 items-center gap-2 font-medium text-amber-800 hover:underline dark:text-amber-200"
              >
                <Star className="size-3.5 shrink-0 fill-amber-400 text-amber-400" />
                <span className="truncate">Star us on GitHub</span>
              </a>
              <button
                type="button"
                onClick={dismissStarCard}
                aria-label="Dismiss GitHub star prompt"
                className="rounded-md p-0.5 text-amber-700/70 hover:text-amber-900 dark:text-amber-300/70 dark:hover:text-amber-100"
              >
                <X className="size-3" />
              </button>
            </div>
          )}
          {account}
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        {/* A floating title bar. */}
        <header className="sticky top-0 z-30 px-3 pt-3 sm:px-5">
          <div
            className={cx(
              "flex h-12 items-center justify-between rounded-full border pr-2 pl-5 transition-[background-color,box-shadow,border-color,backdrop-filter] duration-500",
              scrolled ? "glass" : "border-transparent",
            )}
          >
            <span
              className={cx(
                "truncate text-[15px] font-semibold text-label capitalize transition-[opacity,transform,filter] duration-500 ease-[var(--ease-spring)]",
                scrolled ? "opacity-100" : "translate-y-1 opacity-0 blur-[2px]",
              )}
            >
              {title || "Dashboard"}
            </span>
            <div className="flex items-center gap-2">
              {waiting > 0 && (
                <Link
                  href="/applications"
                  className="pressable inline-flex items-center gap-2 rounded-full bg-amber-500/14 px-3 py-1.5 text-[13px] font-semibold whitespace-nowrap text-amber-700 hover:bg-amber-500/22 dark:text-amber-300"
                >
                  <span className="size-1.5 animate-pulse rounded-full bg-amber-500" />
                  {waiting} waiting for you
                </Link>
              )}
              <ThemeToggle className="glass border" />
            </div>
          </div>
        </header>

        <main className="mx-auto w-full max-w-6xl flex-1 px-4 pt-7 pb-32 sm:px-8 lg:pb-12">
          <ViewTransition key={pathname} enter="page" exit="page" default="none">
            <div>{children}</div>
          </ViewTransition>
        </main>
        <FeedbackPrompt enabled={!!user?.verified && !pathname.startsWith("/onboarding")} />
        <SetupNudge
          enabled={!!user?.verified && !pathname.startsWith("/onboarding") && !pathname.startsWith("/settings")}
          needsAI={!!user && !user.own_llm}
          needsEmail={!!user && !user.onboarding.email}
          needsExtension={!!user && !user.has_extension}
        />
      </div>

      {/* Tab bar (phones): a floating capsule with a lens that slides to the selected tab. */}
      <nav aria-label="Tabs" className="fixed inset-x-3 bottom-[max(12px,env(safe-area-inset-bottom))] z-40 lg:hidden">
        <div ref={tabsRef} className="glass-thick relative mx-auto flex h-[62px] max-w-md items-center justify-between rounded-full border p-1.5" style={{ backgroundColor: "var(--glass-bg-bar)" }}>
          {tabIndicator && tabActive && (
            <span
              aria-hidden
              className="absolute top-1.5 bottom-1.5 left-0 rounded-full bg-fill-strong transition-[transform,width] duration-500 ease-[var(--ease-bounce)]"
              style={{ transform: `translateX(${tabIndicator.pos}px)`, width: tabIndicator.size }}
            />
          )}
          {TABS.map((tab) => {
            const Icon = tab.icon;
            const active = isActive(tab.href);
            return (
              <Link
                key={tab.href}
                href={tab.href}
                data-active={active}
                className={cx(
                  "pressable relative z-10 flex h-full flex-1 flex-col items-center justify-center gap-0.5 rounded-full text-[10px] font-semibold",
                  active ? "text-tint" : "text-label-2",
                )}
              >
                <Icon className="size-[22px]" strokeWidth={active ? 2.3 : 1.9} />
                {tab.label}
                {tab.badgeKey === "applications" && waiting > 0 && (
                  <span className="absolute top-1 right-[22%] min-w-4 rounded-full bg-red-500 px-1 text-center text-[10px] leading-4 text-white">{waiting}</span>
                )}
              </Link>
            );
          })}
          <button
            type="button"
            onClick={() => setSheetOpen(true)}
            data-active={!tabActive}
            className={cx(
              "pressable relative z-10 flex h-full flex-1 flex-col items-center justify-center gap-0.5 rounded-full text-[10px] font-semibold",
              !tabActive ? "text-tint" : "text-label-2",
            )}
          >
            <MoreHorizontal className="size-[22px]" />
            More
          </button>
        </div>
      </nav>

      {/* "More": every page, as a sheet. */}
      {sheetOpen && (
        <div className="fixed inset-0 z-50 lg:hidden" role="dialog" aria-modal="true" aria-label="All pages">
          <div className="absolute inset-0 animate-fade bg-black/25 backdrop-blur-[3px]" onClick={() => setSheetOpen(false)} />
          <div className="glass-thick absolute inset-x-2 bottom-2 flex max-h-[85dvh] animate-sheet flex-col gap-5 overflow-y-auto rounded-[32px] border px-4 pt-3 pb-4">
            <div className="mx-auto h-1.5 w-10 rounded-full bg-zinc-400/50" />
            <div className="flex items-center justify-between px-2">
              <span className="text-[20px] font-bold text-label">FindIntern</span>
              <button onClick={() => setSheetOpen(false)} aria-label="Close" className="pressable flex size-8 items-center justify-center rounded-full bg-fill-strong text-label-2">
                <X className="size-4" strokeWidth={2.5} />
              </button>
            </div>
            {navGroup("Job search", MAIN_NAV, () => setSheetOpen(false))}
            {navGroup("Your setup", CANDIDATE_NAV, () => setSheetOpen(false))}
            {user?.is_admin && navGroup("Administration", ADMIN_NAV, () => setSheetOpen(false))}
            {account}
          </div>
        </div>
      )}
    </div>
  );
}
