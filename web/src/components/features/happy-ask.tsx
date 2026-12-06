"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Sparkles, Star, X } from "lucide-react";

import { REPO_URL } from "@/lib/site";

const STORAGE_KEY = "fi_happy_ask_done";

export type HappyMoment = "reply" | "offer" | "five_star";

const COPY: Record<HappyMoment, string> = {
  reply:
    "Nice—you got a positive reply! Drop a ★ on GitHub to help more students find FindIntern.",
  offer:
    "Congrats on the offer! A ★ on GitHub (or optional tip) helps keep FindIntern free for others.",
  five_star:
    "Thanks for the 5★ rating! Drop a ★ on the GitHub repo too—it helps a ton.",
};

/**
 * One-line support ask shown strictly at happy moments (positive reply, logged offer, 5★ review).
 * Dismisses permanently once closed or clicked.
 */
export function HappyAsk({ moment }: { moment: HappyMoment }) {
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    try {
      if (window.localStorage.getItem(STORAGE_KEY) !== "1") {
        // Defer so we don't trigger a synchronous mount setState warning.
        queueMicrotask(() => setVisible(true));
      }
    } catch {
      // Storage blocked; keep quiet rather than nagging repeatedly.
    }
  }, []);

  function dismiss() {
    setVisible(false);
    try {
      window.localStorage.setItem(STORAGE_KEY, "1");
    } catch {
      // Ignore storage errors.
    }
  }

  if (!visible) return null;

  return (
    <div
      role="status"
      className="flex items-center justify-between gap-3 rounded-2xl border glass px-4 py-2.5 text-xs sm:text-[13px] animate-rise"
    >
      <div className="flex min-w-0 items-center gap-2 text-label-2">
        <Sparkles className="size-3.5 shrink-0 text-amber-500" />
        <span className="truncate sm:whitespace-normal">{COPY[moment]}</span>
      </div>
      <div className="flex shrink-0 items-center gap-2.5">
        <a
          href={REPO_URL}
          target="_blank"
          rel="noreferrer"
          onClick={dismiss}
          className="pressable inline-flex items-center gap-1 rounded-full bg-amber-500/15 px-3 py-1 text-xs font-semibold whitespace-nowrap text-amber-700 hover:bg-amber-500/25 dark:text-amber-300"
        >
          <Star className="size-3 fill-amber-400 text-amber-400" />
          <span>Star on GitHub</span>
        </a>
        <Link
          href="/support"
          onClick={dismiss}
          className="font-semibold whitespace-nowrap text-tint hover:underline underline-offset-4"
        >
          Support
        </Link>
        <button
          type="button"
          onClick={dismiss}
          aria-label="Dismiss support note"
          className="rounded-lg p-1 text-label-3 hover:bg-fill hover:text-label"
        >
          <X className="size-3.5" />
        </button>
      </div>
    </div>
  );
}
