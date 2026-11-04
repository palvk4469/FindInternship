import Link from "next/link";
import { ArrowLeft, Compass } from "lucide-react";

export default function NotFound() {
  return (
    <main className="flex min-h-[70vh] flex-1 flex-col items-center justify-center p-6 text-center">
      <div className="flex flex-col items-center max-w-md rounded-2xl border border-zinc-200/80 bg-white p-8 shadow-sm dark:border-zinc-800/80 dark:bg-zinc-900/60">
        <div className="flex size-14 items-center justify-center rounded-2xl bg-zinc-100 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300">
          <Compass className="size-7" />
        </div>
        <span className="mt-4 font-mono text-xs font-semibold uppercase tracking-wider text-zinc-400">404 Error</span>
        <h1 className="mt-1 text-2xl font-bold tracking-tight text-zinc-900 dark:text-white">Page not found</h1>
        <p className="mt-2 text-sm leading-relaxed text-zinc-500 dark:text-zinc-400">
          The link you followed may be outdated, or the page may have been moved or removed.
        </p>
        <Link
          href="/"
          className="mt-6 inline-flex items-center gap-2 rounded-xl bg-zinc-900 px-4 py-2.5 text-sm font-medium text-white shadow-xs transition hover:bg-zinc-800 dark:bg-white dark:text-zinc-900 dark:hover:bg-zinc-200"
        >
          <ArrowLeft className="size-4" />
          <span>Back to FindIntern</span>
        </Link>
      </div>
    </main>
  );
}
