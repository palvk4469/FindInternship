"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Bell, Building2, Search, Trash2 } from "lucide-react";

import { Alert, Badge, Button, Card, EmptyState, Skeleton } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import type { Settings, Watch } from "@/lib/types";

function jobsLink(w: Watch): string {
  const params = new URLSearchParams();
  if (w.company) params.set("company", w.company);
  if (w.query) params.set("q", w.query);
  return `/jobs?${params.toString()}`;
}

export default function FollowingPage() {
  const [watches, setWatches] = useState<Watch[] | null>(null);
  const [settings, setSettings] = useState<Settings | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<Watch[]>("/watches").then(setWatches).catch((err) => setError(errorMessage(err)));
    api<Settings>("/settings").then(setSettings).catch(() => undefined);
  }, []);

  async function remove(id: string) {
    try {
      await api(`/watches/${id}`, { method: "DELETE" });
      setWatches((ws) => (ws ?? []).filter((w) => w.id !== id));
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  const alertsOff = settings && (!settings.alerts_enabled || (!settings.alerts_email && !settings.telegram_connected));

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-zinc-900 dark:text-white">Following</h1>
        <p className="mt-1 text-sm text-zinc-500 dark:text-zinc-400">
          Companies you follow and searches you saved. When FindIntern finds a new job that fits
          one, it tells you right away by email{settings?.telegram_available ? " or Telegram" : ""},
          along with strong new matches. Follow a company from any job on the{" "}
          <Link href="/jobs" className="font-medium underline">Jobs</Link> page.
        </p>
      </div>

      {error && <Alert tone="error">{error}</Alert>}
      {alertsOff && (
        <Alert tone="warning">
          Instant alerts are turned off, so you&apos;ll only see new jobs here and on the Jobs
          page. <Link href="/settings" className="font-semibold underline">Turn them on in Settings</Link>.
        </Alert>
      )}

      {watches === null ? (
        <div className="flex flex-col gap-3">
          {[1, 2, 3].map((i) => (
            <Skeleton key={i} className="h-20 w-full rounded-2xl" />
          ))}
        </div>
      ) : watches.length === 0 ? (
        <EmptyState
          icon={<Bell className="size-6" />}
          title="You're not following anything yet"
          description="On the Jobs page, press “Follow” on a company you'd like to work for, or search and press “Save this search”."
          action={
            <Link href="/jobs">
              <Button size="sm">Browse jobs</Button>
            </Link>
          }
        />
      ) : (
        <Card>
          <ul className="flex flex-col divide-y divide-zinc-100 dark:divide-zinc-800/80">
            {watches.map((w) => (
              <li key={w.id} className="flex flex-wrap items-center gap-4 py-3.5 first:pt-0 last:pb-0">
                <span className="flex size-9 shrink-0 items-center justify-center rounded-xl bg-indigo-500/10 text-indigo-600 dark:text-indigo-400">
                  {w.company && !w.query ? <Building2 className="size-4" /> : <Search className="size-4" />}
                </span>
                <div className="min-w-0 flex-1">
                  <div className="font-semibold text-sm text-zinc-900 dark:text-white">{w.label}</div>
                  <div className="mt-0.5 flex flex-wrap items-center gap-2 text-xs text-zinc-500 dark:text-zinc-400">
                    <span>
                      {w.open_jobs.toLocaleString("en-IN")} open {w.open_jobs === 1 ? "job" : "jobs"}
                    </span>
                    {w.new_jobs > 0 && <Badge tone="brand">{w.new_jobs} new this month</Badge>}
                  </div>
                </div>
                <Link href={jobsLink(w)} className="text-xs font-semibold text-indigo-600 hover:underline dark:text-indigo-400">
                  See jobs
                </Link>
                <Button size="sm" variant="ghost" icon={<Trash2 className="size-3.5" />} onClick={() => remove(w.id)}>
                  Remove
                </Button>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  );
}
