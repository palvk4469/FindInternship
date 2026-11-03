"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { ApplicationPanel } from "@/components/features/application-panel";
import { Alert, Badge } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { STATUS_LABEL, STATUS_TONE } from "@/lib/applications";
import { SOURCE_NAMES, timeAgo } from "@/lib/format";
import type { Application, ApplicationPage } from "@/lib/types";

const TABS = [
  { key: "needs_action", label: "Needs you" },
  { key: "in_progress", label: "Sending" },
  { key: "sent", label: "Applied" },
  { key: "closed", label: "Closed" },
] as const;
type Tab = (typeof TABS)[number]["key"];

export default function ApplicationsPage() {
  const [tab, setTab] = useState<Tab>("needs_action");
  const [data, setData] = useState<ApplicationPage | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setData(await api<ApplicationPage>("/applications", { query: { group: tab } }));
    } catch (err) {
      setError(errorMessage(err));
    }
  }, [tab]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load();
  }, [load]);

  const onChange = (a: Application) => setData((d) => d && { ...d, items: d.items.map((x) => (x.id === a.id ? a : x)) });

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-semibold">Applications</h1>
        <p className="mt-1 text-sm text-zinc-500">Everything you&apos;ve applied to, and what&apos;s waiting for you. FindIntern never applies to the same job twice.</p>
      </div>
      {error && <Alert tone="error">{error}</Alert>}
      <div className="flex flex-wrap gap-2">
        {TABS.map((t) => (
          <button
            key={t.key}
            onClick={() => { setTab(t.key); setOpen(null); }}
            className={`rounded-full px-3 py-1 text-sm ${tab === t.key ? "bg-zinc-900 text-white dark:bg-white dark:text-zinc-900" : "bg-zinc-100 dark:bg-zinc-800"}`}
          >
            {t.label}{data?.counts[t.key] ? ` (${data.counts[t.key]})` : ""}
          </button>
        ))}
      </div>
      {data?.items.length === 0 && (
        <Alert tone="info">
          {tab === "needs_action" ? <>Nothing needs you right now. Start from your <Link href="/matches" className="underline">matches</Link>.</> : "Nothing here yet."}
        </Alert>
      )}
      <ul className="flex flex-col gap-3">
        {data?.items.map((a) => (
          <li key={a.id} className="rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
            <button className="flex w-full flex-wrap items-center gap-3 text-left" onClick={() => setOpen(open === a.id ? null : a.id)}>
              <div className="min-w-0 flex-1">
                <p className="font-semibold">{a.job.role}</p>
                <p className="text-sm text-zinc-500">
                  {a.job.company} · {a.channel === "email" ? `email to ${a.to_address}` : a.channel === "form" ? "application form" : `apply on ${SOURCE_NAMES[a.job.source] ?? a.job.source}`} · {timeAgo(a.updated_at)}
                </p>
              </div>
              <Badge tone={STATUS_TONE[a.status]}>{STATUS_LABEL[a.status]}</Badge>
            </button>
            {open === a.id && <div className="mt-4"><ApplicationPanel application={a} onChange={onChange} /></div>}
          </li>
        ))}
      </ul>
    </div>
  );
}
