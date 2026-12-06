"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  AlertTriangle,
  BarChart3,
  Clock,
  Inbox,
  MessageSquareReply,
  Send,
  Sparkles,
  TrendingUp,
} from "lucide-react";

import { Alert, Badge, Button, Card, EmptyState, Skeleton } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import type { OutcomeBucket, OutcomesData } from "@/lib/types";

function BucketRows({ buckets, minForRate }: { buckets: OutcomeBucket[]; minForRate: number }) {
  return (
    <ul className="divide-y divide-zinc-100 text-sm dark:divide-zinc-800/80">
      {buckets.map((b) => (
        <li key={b.key} className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0 last:pb-0">
          <div className="min-w-0">
            <p className="font-medium text-zinc-900 dark:text-white">{b.label}</p>
            <p className="mt-0.5 font-mono text-xs text-zinc-500 dark:text-zinc-400">
              {b.sent} sent · {b.replied} replied
              {b.positive > 0 ? ` · ${b.positive} interested` : ""}
            </p>
          </div>
          {b.rate !== null ? (
            <Badge tone={b.rate >= 20 ? "success" : b.rate >= 10 ? "brand" : "neutral"}>
              {b.rate}% reply rate
            </Badge>
          ) : (
            <span className="text-xs text-zinc-400">Need {minForRate}+ sent for rate</span>
          )}
        </li>
      ))}
    </ul>
  );
}

export default function OutcomesPage() {
  const [data, setData] = useState<OutcomesData | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<OutcomesData>("/outcomes").then(setData).catch((err) => setError(errorMessage(err)));
  }, []);

  const maxWeekSent = data ? Math.max(1, ...data.weeks.map((w) => w.sent)) : 1;

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-zinc-900 dark:text-white">Outcomes</h1>
          <p className="mt-1 text-sm text-zinc-500 dark:text-zinc-400">
            What you sent, what got an answer, and what worked best. Private to you.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Link href="/outreach">
            <Button size="sm" variant="secondary" icon={<Send className="size-3.5" />}>
              Outreach
            </Button>
          </Link>
          <Link href="/applications">
            <Button size="sm" variant="secondary">
              Applications
            </Button>
          </Link>
        </div>
      </div>

      {error && <Alert tone="error">{error}</Alert>}

      {data === null && !error ? (
        <div className="flex flex-col gap-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[1, 2, 3, 4].map((i) => (
              <Skeleton key={i} className="h-28 rounded-2xl" />
            ))}
          </div>
          <Skeleton className="h-52 rounded-2xl" />
        </div>
      ) : data && (
        <>
          {!data.tracking && (
            <Alert tone="info">
              Automatic reply tracking is off.{" "}
              <Link href="/settings" className="font-semibold underline">
                Turn on read-only IMAP tracking in Settings
              </Link>{" "}
              to detect replies automatically, or mark replies manually on Outreach and Applications.
            </Alert>
          )}

          {data.total.sent === 0 && data.bounced === 0 ? (
            <EmptyState
              icon={<BarChart3 className="size-6" />}
              title="No sent applications or outreach yet"
              description="Once you send applications or cold emails through FindIntern, your reply rates, weekly activity, and response patterns will show up here."
              action={
                <div className="flex flex-wrap gap-2">
                  <Link href="/matches">
                    <Button size="sm" icon={<Sparkles className="size-3.5" />}>Explore matches</Button>
                  </Link>
                  <Link href="/hiring-now">
                    <Button size="sm" variant="secondary">Browse hiring now</Button>
                  </Link>
                </div>
              }
            />
          ) : (
            <>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <div className="flex flex-col rounded-2xl border border-zinc-200/80 bg-white p-5 shadow-xs dark:border-zinc-800/80 dark:bg-zinc-900/60">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold tracking-wider text-zinc-500 uppercase dark:text-zinc-400">
                      Total sent
                    </span>
                    <div className="flex size-8 items-center justify-center rounded-xl bg-indigo-500/10 text-indigo-600 dark:text-indigo-400">
                      <Send className="size-4" />
                    </div>
                  </div>
                  <div className="mt-3 flex items-baseline gap-2">
                    <span className="font-mono text-2xl font-bold text-zinc-900 dark:text-white">
                      {data.total.sent}
                    </span>
                    {data.bounced > 0 && (
                      <span className="text-xs text-amber-600 dark:text-amber-400">
                        {data.bounced} bounced
                      </span>
                    )}
                  </div>
                </div>

                <div className="flex flex-col rounded-2xl border border-zinc-200/80 bg-white p-5 shadow-xs dark:border-zinc-800/80 dark:bg-zinc-900/60">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold tracking-wider text-zinc-500 uppercase dark:text-zinc-400">
                      Replies
                    </span>
                    <div className="flex size-8 items-center justify-center rounded-xl bg-emerald-500/10 text-emerald-600 dark:text-emerald-400">
                      <MessageSquareReply className="size-4" />
                    </div>
                  </div>
                  <div className="mt-3 flex items-baseline gap-2">
                    <span className="font-mono text-2xl font-bold text-zinc-900 dark:text-white">
                      {data.total.replied}
                    </span>
                    <span className="text-xs text-zinc-500 dark:text-zinc-400">
                      {data.total.rate !== null ? `${data.total.rate}% rate` : `rate at ${data.min_for_rate}+ sent`}
                    </span>
                  </div>
                </div>

                <div className="flex flex-col rounded-2xl border border-zinc-200/80 bg-white p-5 shadow-xs dark:border-zinc-800/80 dark:bg-zinc-900/60">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold tracking-wider text-zinc-500 uppercase dark:text-zinc-400">
                      Interested
                    </span>
                    <div className="flex size-8 items-center justify-center rounded-xl bg-amber-500/10 text-amber-600 dark:text-amber-400">
                      <TrendingUp className="size-4" />
                    </div>
                  </div>
                  <div className="mt-3 flex items-baseline gap-2">
                    <span className="font-mono text-2xl font-bold text-zinc-900 dark:text-white">
                      {data.total.positive}
                    </span>
                    <span className="text-xs text-zinc-500 dark:text-zinc-400">positive replies</span>
                  </div>
                </div>

                <div className="flex flex-col rounded-2xl border border-zinc-200/80 bg-white p-5 shadow-xs dark:border-zinc-800/80 dark:bg-zinc-900/60">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold tracking-wider text-zinc-500 uppercase dark:text-zinc-400">
                      Median reply
                    </span>
                    <div className="flex size-8 items-center justify-center rounded-xl bg-zinc-100 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300">
                      <Clock className="size-4" />
                    </div>
                  </div>
                  <div className="mt-3 flex items-baseline gap-2">
                    <span className="font-mono text-2xl font-bold text-zinc-900 dark:text-white">
                      {data.median_reply_days !== null ? `${data.median_reply_days}d` : "—"}
                    </span>
                    <span className="text-xs text-zinc-500 dark:text-zinc-400">days to reply</span>
                  </div>
                </div>
              </div>

              {data.bounced > 0 && (
                <Alert tone="warning">
                  <span className="inline-flex items-center gap-1.5">
                    <AlertTriangle className="size-4 shrink-0" />
                    {data.bounced} email{data.bounced === 1 ? "" : "s"} bounced and didn&apos;t reach anyone (excluded from reply rates).
                  </span>
                </Alert>
              )}

              <div className="grid gap-4 md:grid-cols-2">
                {data.channels.length > 0 && (
                  <Card title="By channel" icon={<Inbox className="size-5 text-zinc-500" />}>
                    <BucketRows buckets={data.channels} minForRate={data.min_for_rate} />
                  </Card>
                )}

                {data.quality.length > 0 && (
                  <Card title="By outreach reply-worthiness" icon={<Sparkles className="size-5 text-indigo-500" />}>
                    <BucketRows buckets={data.quality} minForRate={data.min_for_rate} />
                  </Card>
                )}

                {data.why_now.length > 0 && (
                  <Card title="By hiring signal" icon={<TrendingUp className="size-5 text-emerald-500" />}>
                    <BucketRows buckets={data.why_now} minForRate={data.min_for_rate} />
                  </Card>
                )}

                <Card title="Last 8 weeks" icon={<BarChart3 className="size-5 text-zinc-500" />}>
                  <div className="flex items-end gap-2 pt-4 h-40">
                    {data.weeks.map((w) => {
                      const sentH = Math.round((w.sent / maxWeekSent) * 100);
                      const repH = w.sent > 0 ? Math.round((w.replied / maxWeekSent) * 100) : 0;
                      const label = new Date(w.week).toLocaleDateString(undefined, { month: "short", day: "numeric" });
                      return (
                        <div key={w.week} className="flex flex-1 flex-col items-center gap-1.5 h-full justify-end">
                          <div className="flex w-full items-end justify-center gap-0.5 flex-1">
                            <div
                              title={`${w.sent} sent`}
                              style={{ height: `${Math.max(w.sent ? 8 : 2, sentH)}%` }}
                              className="w-3 rounded-t-md bg-zinc-300 dark:bg-zinc-700 transition-all"
                            />
                            {w.replied > 0 && (
                              <div
                                title={`${w.replied} replied`}
                                style={{ height: `${Math.max(8, repH)}%` }}
                                className="w-3 rounded-t-md bg-emerald-500 transition-all"
                              />
                            )}
                          </div>
                          <span className="font-mono text-[10px] text-zinc-400 truncate max-w-full">{label}</span>
                        </div>
                      );
                    })}
                  </div>
                  <div className="mt-3 flex items-center gap-4 border-t border-zinc-100 pt-2.5 text-xs text-zinc-500 dark:border-zinc-800">
                    <span className="inline-flex items-center gap-1.5">
                      <span className="size-2.5 rounded-xs bg-zinc-300 dark:bg-zinc-700" /> Sent
                    </span>
                    <span className="inline-flex items-center gap-1.5">
                      <span className="size-2.5 rounded-xs bg-emerald-500" /> Replied
                    </span>
                  </div>
                </Card>
              </div>
            </>
          )}
        </>
      )}
    </div>
  );
}
