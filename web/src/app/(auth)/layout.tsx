import Link from "next/link";

import { ThemeToggle } from "@/components/theme-toggle";

export default function AuthLayout({ children }: LayoutProps<"/">) {
  return (
    <div className="relative flex min-h-screen flex-col items-center justify-center overflow-hidden bg-fill px-4 py-12">
      <div className="absolute top-4 right-4 z-20">
        <ThemeToggle className="glass border" />
      </div>
      <div aria-hidden className="pointer-events-none absolute inset-0 bg-grid" />
      <div aria-hidden className="pointer-events-none absolute inset-0 bg-spotlight" />

      <div className="relative z-10 mb-8 flex flex-col items-center text-center">
        <Link href="/" className="flex items-center gap-2.5 transition hover:opacity-90">
          <div className="flex size-9 items-center justify-center rounded-xl bg-tint text-sm font-bold tracking-tight text-white shadow-xs">
            FI
          </div>
          <span className="text-xl font-bold tracking-tight text-zinc-900 dark:text-white">
            FindIntern
          </span>
        </Link>
        <p className="mt-1.5 text-xs text-zinc-500 dark:text-zinc-400">
          Internship &amp; job applications, with you in control
        </p>
      </div>

      <div className="relative z-10 w-full max-w-sm rounded-2xl border glass-thick p-8">
        {children}
      </div>

      <div className="relative z-10 mt-8 text-center text-xs text-zinc-500 dark:text-zinc-400">
        <Link href="/" className="hover:text-zinc-800 dark:hover:text-zinc-200">
          ← Back to home
        </Link>
      </div>
    </div>
  );
}
