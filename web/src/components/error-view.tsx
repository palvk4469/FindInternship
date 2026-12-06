"use client";

import Link from "next/link";
import { useEffect } from "react";
import { AlertTriangle, RotateCcw } from "lucide-react";

const RELOADED = "fi:chunk-reload";

/** A new deploy removes the old build's scripts; a tab opened before it fails to load them. */
function isStaleBuild(error: Error): boolean {
  return /ChunkLoadError|Loading (CSS )?chunk|dynamically imported module|MIME type/i.test(`${error.name} ${error.message}`);
}

export function ErrorView({
  error,
  retry,
  home = false,
}: {
  error: Error & { digest?: string };
  retry: () => void;
  home?: boolean;
}) {
  useEffect(() => {
    console.error(error);
    // Reload to pick up the current build, at most once every 30 seconds so it can't loop.
    const last = Number(sessionStorage.getItem(RELOADED) ?? 0);
    if (isStaleBuild(error) && Date.now() - last > 30_000) {
      sessionStorage.setItem(RELOADED, String(Date.now()));
      window.location.reload();
    }
  }, [error]);

  return (
    <div className="flex min-h-[60vh] flex-1 flex-col items-center justify-center p-6 text-center">
      <div className="flex max-w-md flex-col items-center rounded-3xl border glass p-8">
        <div className="flex size-14 items-center justify-center rounded-2xl bg-red-500/10 text-red-600 dark:text-red-400">
          <AlertTriangle className="size-7" />
        </div>
        <h1 className="mt-4 text-2xl font-bold tracking-tight text-label">Something went wrong</h1>
        <p className="mt-2 text-sm leading-relaxed text-label-2">
          Please try again. If it keeps happening, reload the page.
        </p>
        <div className="mt-6 flex flex-wrap items-center justify-center gap-2">
          <button
            onClick={() => {
              sessionStorage.removeItem(RELOADED);
              retry();
            }}
            className="pressable inline-flex items-center gap-2 rounded-full bg-tint px-4 py-2.5 text-sm font-medium text-white hover:bg-tint-hover"
          >
            <RotateCcw className="size-4" />
            <span>Try again</span>
          </button>
          {home && (
            <Link href="/dashboard" className="pressable rounded-full border border-separator px-4 py-2.5 text-sm font-medium text-label">
              Go to Dashboard
            </Link>
          )}
        </div>
        {error.digest && <p className="mt-4 text-[11px] text-label-3">Error ID: {error.digest}</p>}
      </div>
    </div>
  );
}
