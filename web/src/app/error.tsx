"use client";

import { AlertTriangle, RotateCcw } from "lucide-react";

export default function ErrorPage({ retry }: { error: Error & { digest?: string }; retry: () => void }) {
  return (
    <main className="flex min-h-[70vh] flex-1 flex-col items-center justify-center p-6 text-center">
      <div className="flex flex-col items-center max-w-md rounded-2xl border glass p-8">
        <div className="flex size-14 items-center justify-center rounded-2xl bg-red-500/10 text-red-600 dark:text-red-400">
          <AlertTriangle className="size-7" />
        </div>
        <h1 className="mt-4 text-2xl font-bold tracking-tight text-zinc-900 dark:text-white">Something went wrong</h1>
        <p className="mt-2 text-sm leading-relaxed text-zinc-500 dark:text-zinc-400">
          Please try again. If it keeps happening, reload the page.
        </p>
        <button
          onClick={() => retry()}
          className="mt-6 inline-flex items-center gap-2 rounded-full bg-tint px-4 py-2.5 text-sm font-medium text-white shadow-xs transition hover:bg-tint-hover pressable"
        >
          <RotateCcw className="size-4" />
          <span>Try again</span>
        </button>
      </div>
    </main>
  );
}
