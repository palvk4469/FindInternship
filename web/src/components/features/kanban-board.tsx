"use client";

import { useState } from "react";
import { AlertCircle, Archive, ArrowRight, CheckCircle2, Clock, FileText, Mail, Send } from "lucide-react";

import { ApplicationPanel } from "@/components/features/application-panel";
import { Badge, Modal } from "@/components/ui";
import { STATUS_LABEL, STATUS_TONE } from "@/lib/applications";
import { SOURCE_NAMES, timeAgo } from "@/lib/format";
import type { Application } from "@/lib/types";

type Column = {
  id: string;
  title: string;
  icon: React.ComponentType<{ className?: string }>;
  iconClass: string;
  statuses: Application["status"][];
  empty: string;
};

const COLUMNS: Column[] = [
  { id: "needs_action", title: "Needs you", icon: AlertCircle, iconClass: "bg-amber-500/10 text-amber-600 dark:text-amber-400", statuses: ["needs_action", "ready"], empty: "You're all caught up." },
  { id: "in_progress", title: "In progress", icon: Clock, iconClass: "bg-indigo-500/10 text-indigo-600 dark:text-indigo-400", statuses: ["preparing", "queued", "submitting"], empty: "Applications being prepared or sent show here." },
  { id: "submitted", title: "Applied", icon: CheckCircle2, iconClass: "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400", statuses: ["submitted", "replied"], empty: "Sent applications land here. Replies are flagged." },
  { id: "closed", title: "Closed", icon: Archive, iconClass: "bg-zinc-200/60 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-400", statuses: ["skipped", "failed", "withdrawn"], empty: "Skipped and withdrawn ones." },
];

/** "Apply on Internshala: FindIntern prepared everything…" → "Apply on Internshala". */
function nextStep(reason: string): string {
  const head = reason.split(/[:.]/)[0].trim();
  if (!head) return "Open to finish";
  return head.length <= 26 ? head : head.split(/\s+/).slice(0, 3).join(" ");
}

function ChannelLabel({ app }: { app: Application }) {
  const Icon = app.channel === "email" ? Mail : app.channel === "form" ? FileText : Send;
  const label = app.channel === "email" ? "Email" : app.channel === "form" ? "Application form" : SOURCE_NAMES[app.job.source] ?? app.job.source;
  return (
    <span className="inline-flex items-center gap-1 rounded-md bg-fill-strong px-1.5 py-0.5">
      <Icon className="size-3" />
      {label}
    </span>
  );
}

export function KanbanBoard({ items, onChange }: { items: Application[]; onChange: (a: Application) => void }) {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const selected = items.find((a) => a.id === selectedId) ?? null;

  return (
    <>
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {COLUMNS.map((col) => {
          const Icon = col.icon;
          const cards = items.filter((a) => col.statuses.includes(a.status));
          return (
            <section key={col.id} className="flex flex-col rounded-3xl border border-separator bg-fill p-3.5">
              <div className="mb-3 flex items-center justify-between border-b border-separator pb-3">
                <div className="flex items-center gap-2">
                  <div className={`flex size-6 items-center justify-center rounded-lg ${col.iconClass}`}>
                    <Icon className="size-3.5" />
                  </div>
                  <h2 className="text-sm font-semibold tracking-tight text-zinc-900 dark:text-white">{col.title}</h2>
                </div>
                <span className="flex h-6 min-w-6 items-center justify-center rounded-full bg-fill-strong px-2 tabular-nums text-xs font-semibold text-label-2">
                  {cards.length}
                </span>
              </div>

              <div className="flex flex-1 flex-col gap-3 xl:min-h-80">
                {cards.length === 0 ? (
                  <p className="flex flex-1 items-center justify-center rounded-xl border border-dashed border-separator p-4 text-center text-xs text-zinc-500 dark:text-zinc-400">
                    {col.empty}
                  </p>
                ) : (
                  cards.map((a) => (
                    <button
                      key={a.id}
                      onClick={() => setSelectedId(a.id)}
                      className="flex flex-col gap-2 rounded-2xl border glass glass-interactive p-3.5 text-left"
                    >
                      <span className="line-clamp-2 text-sm font-semibold text-zinc-900 dark:text-white">{a.job.role}</span>
                      <span className="truncate text-xs font-medium text-zinc-500 dark:text-zinc-400">{a.job.company}</span>
                      <span className="flex flex-wrap items-center gap-1.5 text-[11px] text-zinc-500 dark:text-zinc-400">
                        <ChannelLabel app={a} />
                        {a.auto && <span className="rounded-md bg-emerald-500/10 px-1.5 py-0.5 font-medium text-emerald-700 dark:text-emerald-400">Auto</span>}
                        <span className="ml-auto">{timeAgo(a.updated_at)}</span>
                      </span>
                      {/* The column already says most of this; these statuses say what to do next. */}
                      {["ready", "queued", "submitting", "preparing", "failed", "withdrawn"].includes(a.status) && (
                        <span><Badge tone={STATUS_TONE[a.status]}>{STATUS_LABEL[a.status]}</Badge></span>
                      )}
                      {a.action_reason && a.status === "needs_action" && (
                        <span className="flex items-center gap-1.5 border-t border-separator pt-2 text-xs font-semibold text-tint" title={a.action_reason}>
                          <span className="truncate">{nextStep(a.action_reason)}</span>
                          <ArrowRight className="size-3.5 shrink-0" />
                        </span>
                      )}
                    </button>
                  ))
                )}
              </div>
            </section>
          );
        })}
      </div>

      {selected && (
        <Modal isOpen onClose={() => setSelectedId(null)} title={`${selected.job.role} · ${selected.job.company}`}>
          <ApplicationPanel application={selected} onChange={onChange} />
        </Modal>
      )}
    </>
  );
}
