"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { Menu, Star, X } from "lucide-react";

import { GlassButton } from "@/components/liquid-glass";
import { OperatorNote } from "@/components/operator-note";
import { ThemeToggle } from "@/components/theme-toggle";
import { REPO_URL } from "@/lib/site";

const NAV_LINKS = [
  { href: "/try", label: "Try it" },
  { href: "/internships", label: "Openings" },
  { href: "/programs", label: "Programs" },
  { href: "/paths", label: "Paths" },
  { href: "/check", label: "Offer check" },
  { href: "/reviews", label: "Reviews" },
];

/** The FindIntern mark. The favicon, app icons and social image draw the same tile. */
export function BrandMark({ className = "size-7 rounded-[8px] text-[11px]" }: { className?: string }) {
  return (
    <span
      aria-hidden
      className={`flex shrink-0 items-center justify-center bg-gradient-to-b from-[#3d9bff] to-[#0062e6] font-bold text-white shadow-[inset_0_1px_0_rgb(255_255_255/0.35),0_2px_6px_rgb(0_98_230/0.3)] ${className}`}
    >
      FI
    </span>
  );
}

export function SiteLogo() {
  return (
    <Link href="/" className="pressable flex shrink-0 items-center gap-2.5 font-semibold text-label">
      <BrandMark />
      <span className="text-[16px] whitespace-nowrap">FindIntern</span>
    </Link>
  );
}

export function SiteHeader() {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);

  return (
    <header className="sticky top-0 z-40 px-3 pt-3">
      <nav aria-label="Main" className="glass mx-auto flex h-14 max-w-5xl items-center justify-between gap-2 rounded-full border pr-1.5 pl-4 sm:gap-4 sm:pr-2 sm:pl-5">
        <div className="flex items-center gap-6">
          <SiteLogo />
          <div className="hidden items-center gap-0.5 md:flex">
            {NAV_LINKS.map((item) => {
              const active = pathname === item.href;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`pressable rounded-full px-3.5 py-1.5 text-[14px] font-medium whitespace-nowrap ${
                    active ? "bg-fill-strong text-label" : "text-label-2 hover:bg-fill hover:text-label"
                  }`}
                >
                  {item.label}
                </Link>
              );
            })}
          </div>
        </div>

        <div className="flex shrink-0 items-center gap-1 sm:gap-1.5">
          {/* On the smallest phones the theme switch moves into the menu, so the bar fits. */}
          <span className="hidden min-[360px]:contents">
            <ThemeToggle />
          </span>
          <a
            href={REPO_URL}
            target="_blank"
            rel="noreferrer"
            className="pressable hidden items-center gap-1.5 rounded-full border border-separator bg-fill px-3 py-1.5 text-[13px] font-medium whitespace-nowrap text-label hover:bg-fill-strong sm:inline-flex"
          >
            <Star className="size-3.5 fill-amber-400 text-amber-400" />
            <span>Star</span>
          </a>
          <Link
            href="/login"
            className="pressable hidden rounded-full px-4 py-2 text-[14px] font-medium whitespace-nowrap text-label hover:bg-fill sm:inline-flex"
          >
            Log in
          </Link>
          <GlassButton asChild material="tinted" size="md" className="rounded-full bg-tint font-semibold text-white">
            <Link href="/signup">Get started</Link>
          </GlassButton>
          <button
            type="button"
            aria-label={open ? "Close navigation" : "Open navigation"}
            onClick={() => setOpen((v) => !v)}
            className="pressable inline-flex rounded-full p-2.5 text-label-2 hover:bg-fill md:hidden"
          >
            {open ? <X className="size-5" /> : <Menu className="size-5" />}
          </button>
        </div>
      </nav>

      {open && (
        <div className="glass-thick mx-auto mt-2 max-w-5xl animate-sheet rounded-[28px] border p-3 md:hidden">
          <div className="flex flex-col gap-0.5">
            {NAV_LINKS.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setOpen(false)}
                className="pressable rounded-2xl px-4 py-3 text-[16px] font-medium text-label hover:bg-fill"
              >
                {item.label}
              </Link>
            ))}
            <a
              href={REPO_URL}
              target="_blank"
              rel="noreferrer"
              onClick={() => setOpen(false)}
              className="pressable flex items-center gap-2 rounded-2xl px-4 py-3 text-[16px] font-medium text-label hover:bg-fill"
            >
              <Star className="size-4 fill-amber-400 text-amber-400" />
              <span>Star on GitHub</span>
            </a>
            <Link
              href="/login"
              onClick={() => setOpen(false)}
              className="pressable mt-2 rounded-full bg-fill-strong px-4 py-3 text-center text-[15px] font-semibold text-label"
            >
              Log in
            </Link>
            <div className="mt-1 flex items-center justify-between px-4 py-1 text-[15px] font-medium text-label min-[360px]:hidden">
              <span>Theme</span>
              <ThemeToggle />
            </div>
          </div>
        </div>
      )}
    </header>
  );
}

export function SiteFooter() {
  return (
    <footer className="mt-12 border-t border-separator">
      <div className="mx-auto max-w-6xl px-5 py-12">
        <OperatorNote className="mb-8" />
        <div className="grid gap-8 sm:grid-cols-2 lg:grid-cols-4">
          <div className="flex flex-col gap-3">
            <SiteLogo />
            <p className="text-xs leading-relaxed text-zinc-500 dark:text-zinc-400">
              Open-source internship and fresher job search, truthful resume tailoring, and direct outreach with you in control.
            </p>
            <span className="tabular-nums text-[11px] text-zinc-400">MIT License · Self-hostable</span>
          </div>

          <div className="flex flex-col gap-2 text-sm">
            <span className="text-[13px] font-semibold text-zinc-400">Explore</span>
            <Link href="/try" className="text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-white">Try with your resume</Link>
            <Link href="/internships" className="text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-white">Internships and fresher jobs</Link>
            <Link href="/programs" className="text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-white">Paid programs</Link>
            <Link href="/paths" className="text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-white">Career paths</Link>
            <Link href="/reviews" className="text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-white">Student reviews</Link>
            <Link href="/extension" className="text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-white">Browser extension</Link>
          </div>

          <div className="flex flex-col gap-2 text-sm">
            <span className="text-[13px] font-semibold text-zinc-400">Free Tools</span>
            <Link href="/tools/match" className="text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-white">Resume vs a job</Link>
            <Link href="/check" className="text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-white">Is an offer real?</Link>
            <Link href="/login" className="text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-white">Sign in</Link>
            <Link href="/signup" className="text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-white">Create account</Link>
          </div>

          <div className="flex flex-col gap-2 text-sm">
            <span className="text-[13px] font-semibold text-zinc-400">Trust &amp; Code</span>
            <Link href="/privacy" className="text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-white">Privacy policy</Link>
            <Link href="/contacts/optout" className="text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-white">Remove my email</Link>
            <Link href="/support" className="text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-white">Support FindIntern</Link>
            <a href={REPO_URL} className="text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-white">Source code</a>
            <a href={`${REPO_URL}/blob/main/SECURITY.md`} className="text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-white">Report security issue</a>
          </div>
        </div>
      </div>
    </footer>
  );
}
