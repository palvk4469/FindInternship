"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Bell, Building2, Lightbulb, Search, Trash2 } from "lucide-react";

import { SignalChip } from "@/components/features/signal-chip";
import { Alert, Badge, Button, Card, EmptyState, Input, Skeleton, useAction } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import type { Message, Settings, Watch } from "@/lib/types";

function SuggestCompany() {
  const [company, setCompany] = useState("");
  const [url, setUrl] = useState("");
  const send = useAction();

  return (
    <Card
      title="Missing a company?"
      description="Tell us which company you'd like FindIntern to watch. If it has a public job board, it can be added for everyone."
      icon={<Lightbulb className="size-5 text-zinc-500" />}
    >
      <form
        className="flex flex-wrap items-end gap-3"
        onSubmit={async (e) => {
          e.preventDefault();
          const done = await send.run(
            () => api<Message>("/suggestions", { json: { company: company.trim(), url: url.trim() } }),
            (r) => r.message,
          );
          if (done) {
            setCompany("");
            setUrl("");
          }
        }}
      >
        <div className="min-w-48 flex-1">
          <Input label="Company" required maxLength={200} value={company} onChange={(e) => setCompany(e.target.value)} placeholder="e.g. Zepto" />
        </div>
        <div className="min-w-48 flex-1">
          <Input label="Careers page (optional)" type="url" maxLength={500} value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://…" />
        </div>
        <Button type="submit" variant="secondary" loading={send.pending}>
          Suggest
        </Button>
        {send.error && <p className="w-full text-xs text-red-500">{send.error}</p>}
        {send.success && <p className="w-full text-xs text-emerald-600">{send.success}</p>}
      </form>
    </Card>
  );
}

function jobsLink(w: Watch): string {
  const params = new URLSearchParams();
  if (w.company) params.set("company", w.company);
  if (w.query) params.set("q", w.query);
  if (w.filters.job_type) params.set("type", w.filters.job_type);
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
          <ul className="flex flex-col divide-y divide-separator">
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
                    {w.signal && <SignalChip signal={w.signal} />}
                    {w.usually_opens ? (
                      <span>Usually posts internships in {w.usually_opens}</span>
                    ) : (
                      w.history.length > 0 && (
                        <span>
                          Posted internships in{" "}
                          {w.history
                            .slice(-4)
                            .map((m) => new Date(`${m}-01T00:00:00`).toLocaleDateString("en-IN", { month: "short", year: "numeric" }))
                            .join(", ")}
                        </span>
                      )
                    )}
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

      <SuggestCompany />
    </div>
  );
}
