import { Megaphone, TrendingUp } from "lucide-react";

import { safeHref, timeAgo } from "@/lib/format";
import type { Signal } from "@/lib/types";

const SOURCE_LABELS: Record<string, string> = {
  inc42: "Inc42",
  yourstory: "YourStory",
  techcrunch: "TechCrunch",
  hn: "Hacker News",
};

/** "Raised $20 Mn · 3 days ago", linking to the headline it came from. */
export function SignalChip({ signal }: { signal: Signal }) {
  const Icon = signal.kind === "funding" ? TrendingUp : Megaphone;
  const label =
    signal.kind === "funding"
      ? `Raised ${signal.amount || "funding"}`
      : `Hiring post on ${SOURCE_LABELS[signal.source] ?? signal.source}`;
  return (
    <a
      href={safeHref(signal.url)}
      target="_blank"
      rel="noreferrer"
      title={`${signal.title} (${SOURCE_LABELS[signal.source] ?? signal.source})`}
      className="inline-flex items-center gap-1 rounded-full border border-violet-500/20 bg-violet-500/10 px-2.5 py-0.5 text-xs font-medium text-violet-700 hover:bg-violet-500/15 dark:text-violet-300"
    >
      <Icon className="size-3" /> {label} · {timeAgo(signal.published_at)}
    </a>
  );
}
