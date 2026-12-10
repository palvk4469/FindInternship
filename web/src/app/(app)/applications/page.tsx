"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Inbox, Kanban, List, Plus } from "lucide-react";

import { GlassTabs } from "@/components/liquid-glass";
import { ApplicationPanel } from "@/components/features/application-panel";
import { KanbanBoard } from "@/components/features/kanban-board";
import { Alert, Badge, Button, EmptyState, Skeleton } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { STATUS_LABEL, STATUS_TONE } from "@/lib/applications";
import { SOURCE_NAMES, timeAgo } from "@/lib/format";
import type { Application, ApplicationPage } from "@/lib/types";

const TABS = [
  { key: "needs_action", label: "Needs you" },
  { key: "in_progress", label: "In progress" },
  { key: "sent", label: "Applied" },
  { key: "closed", label: "Closed" },
] as const;
type Tab = (typeof TABS)[number]["key"];

export default function ApplicationsPage() {
  // The board needs width; phones start on the list. Chosen after mount, so there's one fetch.
  const [view, setView] = useState<"kanban" | "list" | null>(null);
  const [tab, setTab] = useState<Tab>("needs_action");
  const [data, setData] = useState<ApplicationPage | null>(null);
  const [allData, setAllData] = useState<Application[] | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Load single group for list view
  const loadGroup = useCallback(async () => {
    try {
      const res = await api<ApplicationPage>("/applications", { query: { group: tab } });
      setData(res);
      setError(null);
    } catch (err) {
      setError(errorMessage(err));
    }
  }, [tab]);

  // Load all for kanban view
  const loadAll = useCallback(async () => {
    try {
      const [needs, prog, sent, closed] = await Promise.all([
        api<ApplicationPage>("/applications", { query: { group: "needs_action" } }),
        api<ApplicationPage>("/applications", { query: { group: "in_progress" } }),
        api<ApplicationPage>("/applications", { query: { group: "sent" } }),
        api<ApplicationPage>("/applications", { query: { group: "closed" } }),
      ]);
      const combined = [...needs.items, ...prog.items, ...sent.items, ...closed.items];
      setAllData(combined);
      setData(needs);
      setError(null);
    } catch (err) {
      setError(errorMessage(err));
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setView((v) => v ?? (window.matchMedia("(max-width: 767px)").matches ? "list" : "kanban"));
  }, []);

  useEffect(() => {
    if (view === null) return;
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (view === "kanban") void loadAll();
    else void loadGroup();
  }, [view, loadAll, loadGroup]);

  const onChange = (a: Application) => {
    setData((d) => d && { ...d, items: d.items.map((x) => (x.id === a.id ? a : x)) });
    setAllData((list) => list && list.map((x) => (x.id === a.id ? a : x)));
  };

  return (
    <div className="flex flex-col gap-6">
      {/* Page Title & View Toggle */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-zinc-900 dark:text-white">
            Applications
          </h1>
          <p className="mt-1 text-sm text-zinc-500 dark:text-zinc-400">
            Everything you&apos;ve applied to, and what&apos;s waiting for you. FindIntern never applies to the same job twice.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <GlassTabs
            aria-label="Applications view mode"
            value={view ?? "kanban"}
            onValueChange={setView}
            size="sm"
            options={[
              { value: "kanban", label: "Board", icon: <Kanban /> },
              { value: "list", label: "List", icon: <List /> },
            ]}
          />

          <Link href="/matches">
            <Button size="sm" icon={<Plus className="size-3.5" />}>
              Find more matches
            </Button>
          </Link>
        </div>
      </div>

      {error && <Alert tone="error">{error}</Alert>}

      {/* Render Active View */}
      {view === "kanban" ? (
        !allData ? (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
            {[1, 2, 3, 4].map((col) => (
              <div key={col} className="flex flex-col gap-3 rounded-2xl border border-separator bg-fill p-4">
                <Skeleton className="h-5 w-24" />
                <Skeleton className="h-28 rounded-xl" />
                <Skeleton className="h-28 rounded-xl" />
              </div>
            ))}
          </div>
        ) : (
          <KanbanBoard items={allData} onChange={onChange} />
        )
      ) : (
        <div className="flex flex-col gap-4">
          {/* List View Tabs */}
          <div className="flex flex-wrap gap-2 border-b border-separator pb-3">
            {TABS.map((t) => (
              <button
                key={t.key}
                onClick={() => {
                  setTab(t.key);
                  setOpen(null);
                }}
                className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-1.5 text-xs font-semibold transition ${
                  tab === t.key
                    ? "bg-tint text-white shadow-xs"
                    : "bg-fill-strong text-zinc-600 hover:bg-fill-strong dark:text-zinc-400"
                }`}
              >
                <span>{t.label}</span>
                {data?.counts[t.key] ? (
                  <span className="rounded-full bg-white/20 px-1.5 py-0.5 text-[10px] tabular-nums">
                    {data.counts[t.key]}
                  </span>
                ) : null}
              </button>
            ))}
          </div>

          {!data ? (
            <div className="flex flex-col gap-3">
              {[1, 2, 3].map((i) => (
                <div key={i} className="flex flex-col gap-2 rounded-2xl border glass p-5">
                  <Skeleton className="h-5 w-1/3" />
                  <Skeleton className="h-4 w-1/2" />
                </div>
              ))}
            </div>
          ) : data.items.length === 0 ? (
            <EmptyState
              icon={<Inbox className="size-6" />}
              title="No applications in this view"
              description={
                tab === "needs_action"
                  ? "Nothing requires your manual sign-off or submission right now."
                  : tab === "in_progress"
                    ? "No applications are currently being prepared or queued."
                    : tab === "sent"
                      ? "You haven't submitted any applications yet."
                      : "No closed or withdrawn applications."
              }
              action={
                <Link href="/matches">
                  <Button size="sm" icon={<Plus className="size-3.5" />}>
                    Explore job matches
                  </Button>
                </Link>
              }
            />
          ) : (
            <ul className="flex flex-col gap-3">
              {data.items.map((a) => (
              <li
                key={a.id}
                className="rounded-2xl border glass p-5 glass-interactive"
              >
                <button
                  className="flex w-full flex-wrap items-center gap-3 text-left"
                  onClick={() => setOpen(open === a.id ? null : a.id)}
                >
                  <div className="min-w-0 flex-1">
                    <p className="font-semibold text-zinc-900 dark:text-white">{a.job.role}</p>
                    <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-0.5">
                      {a.job.company} ·{" "}
                      {a.channel === "email"
                        ? `email to ${a.to_address}`
                        : a.channel === "form"
                        ? "application form"
                        : `apply on ${SOURCE_NAMES[a.job.source] ?? a.job.source}`}{" "}
                      · {timeAgo(a.updated_at)}
                    </p>
                  </div>
                  <Badge tone={STATUS_TONE[a.status]}>{STATUS_LABEL[a.status]}</Badge>
                </button>
                {open === a.id && (
                  <div className="mt-4 border-t border-separator pt-4">
                    <ApplicationPanel application={a} onChange={onChange} />
                  </div>
                )}
              </li>
            ))}
          </ul>
          )}
        </div>
      )}
    </div>
  );
}
