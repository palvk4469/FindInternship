"use client";

import { useEffect, useState } from "react";
import { Star, X } from "lucide-react";

import { REPO_URL } from "@/lib/site";

const KEY = "fi_star_nudge";
const ASK_AGAIN_AFTER = 30 * 24 * 60 * 60 * 1000; // "Not now" waits a month

/** A small, dismissible ask for a GitHub star, shown only once FindIntern has found the
 *  student something (so it never greets a new visitor). Gone for good after they star. */
export function StarNudge({ enabled }: { enabled: boolean }) {
  const [show, setShow] = useState(false);

  useEffect(() => {
    if (!enabled) return;
    try {
      const seen = localStorage.getItem(KEY);
      const due = !seen || (seen !== "starred" && Date.now() - Number(seen) > ASK_AGAIN_AFTER);
      // Reading localStorage needs the browser, so this runs after the first render.
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setShow(due);
    } catch {
      // Private mode: don't ask.
    }
  }, [enabled]);

  const remember = (value: string) => {
    try {
      localStorage.setItem(KEY, value);
    } catch {
      // Private mode: it simply asks again next time.
    }
    setShow(false);
  };

  if (!show) return null;
  return (
    <div className="flex items-start gap-3 rounded-2xl border border-amber-300/50 bg-amber-50/70 p-4 dark:border-amber-400/20 dark:bg-amber-400/10">
      <Star className="mt-0.5 size-5 shrink-0 fill-amber-400 text-amber-400" />
      <div className="min-w-0 flex-1">
        <p className="text-[15px] font-semibold text-label">Finding FindIntern useful?</p>
        <p className="mt-0.5 text-sm text-label-2">
          It&apos;s free and open source. A star on GitHub helps other students find it.
        </p>
        <a
          href={REPO_URL}
          target="_blank"
          rel="noreferrer"
          onClick={() => remember("starred")}
          className="pressable mt-3 inline-flex items-center gap-1.5 rounded-full bg-label px-4 py-2 text-sm font-semibold text-background"
        >
          <Star className="size-4 fill-amber-400 text-amber-400" />
          Star on GitHub
        </a>
      </div>
      <button
        type="button"
        aria-label="Not now"
        onClick={() => remember(String(Date.now()))}
        className="pressable -m-1 rounded-full p-1.5 text-label-2 hover:bg-fill"
      >
        <X className="size-4" />
      </button>
    </div>
  );
}
