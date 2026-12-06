"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Bell, BellRing, CalendarDays, ExternalLink } from "lucide-react";

import { Alert, Badge, Button, Skeleton } from "@/components/ui";
import { ApiError, api, errorMessage } from "@/lib/api";

type Program = {
  id: string;
  name: string;
  url: string;
  kind: string;
  what: string;
  eligibility: string;
  stipend: string;
  length: string;
  applications: string;
  last_verified: string;
  opening_soon: boolean;
  open_months: number[];
};

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** The next twelve months, with the programs whose applications usually open in each. */
function OpeningCalendar({ programs }: { programs: Program[] }) {
  const now = new Date();
  const months = Array.from({ length: 12 }, (_, i) => {
    const d = new Date(now.getFullYear(), now.getMonth() + i, 1);
    return { month: d.getMonth() + 1, label: `${MONTHS[d.getMonth()]} ${String(d.getFullYear()).slice(2)}` };
  });
  const dated = programs.filter((p) => p.open_months.length > 0);
  if (dated.length === 0) return null;
  return (
    <section className="rounded-2xl border border-zinc-200 p-5 dark:border-zinc-800">
      <h2 className="flex items-center gap-2 font-semibold text-zinc-900 dark:text-white">
        <CalendarDays className="size-4" /> When applications usually open
      </h2>
      <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
        From past dates on each official site. This year&apos;s dates can move, so check the official page.
      </p>
      <ol className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-6">
        {months.map(({ month, label }, i) => {
          const opening = dated.filter((p) => p.open_months.includes(month));
          return (
            <li
              key={label}
              className={`rounded-xl border p-2.5 text-xs ${
                i === 0 ? "border-indigo-300 dark:border-indigo-800" : "border-zinc-200 dark:border-zinc-800"
              } ${opening.length ? "bg-indigo-50/60 dark:bg-indigo-950/30" : ""}`}
            >
              <div className="font-mono font-semibold text-zinc-500 dark:text-zinc-400">{label}</div>
              <ul className="mt-1 flex flex-col gap-0.5">
                {opening.map((p) => (
                  <li key={p.id}>
                    <a href={`#${p.id}`} className="font-medium text-zinc-800 hover:underline dark:text-zinc-200">
                      {p.name.replace(/ \(.*\)$/, "")}
                    </a>
                  </li>
                ))}
              </ul>
            </li>
          );
        })}
      </ol>
    </section>
  );
}

const FIELDS: [keyof Program, string][] = [
  ["eligibility", "Who can apply"],
  ["stipend", "Pay"],
  ["length", "Length"],
  ["applications", "Applications"],
];

export function ProgramList() {
  const [data, setData] = useState<{ note: string; programs: Program[] } | null>(null);
  const [error, setError] = useState<string | null>(null);
  // null: not signed in. Otherwise the programs you asked to be reminded about.
  const [reminders, setReminders] = useState<Set<string> | null>(null);

  useEffect(() => {
    api<{ note: string; programs: Program[] }>("/programs")
      .then(setData)
      .catch((err) => setError(errorMessage(err)));
    api<string[]>("/programs/reminders")
      .then((ids) => setReminders(new Set(ids)))
      .catch((err) => {
        if (!(err instanceof ApiError && (err.status === 401 || err.status === 403))) setError(errorMessage(err));
      });
  }, []);

  async function toggle(id: string) {
    if (!reminders) return;
    const on = reminders.has(id);
    try {
      await api(`/programs/${id}/reminder`, { method: on ? "DELETE" : "PUT" });
      const next = new Set(reminders);
      if (on) next.delete(id);
      else next.add(id);
      setReminders(next);
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  if (error) return <Alert tone="error">{error}</Alert>;
  if (!data) {
    return (
      <div className="flex flex-col gap-4">
        <Skeleton className="h-36 rounded-2xl" />
        <Skeleton className="h-44 rounded-2xl" />
        <Skeleton className="h-44 rounded-2xl" />
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-5">
      <p className="text-sm leading-relaxed text-zinc-500 dark:text-zinc-400">{data.note}</p>
      <OpeningCalendar programs={data.programs} />
      <ul className="flex flex-col gap-4">
        {data.programs.map((p) => (
          <li key={p.id} id={p.id} className="scroll-mt-6 rounded-2xl border border-zinc-200 p-5 dark:border-zinc-800">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-lg font-semibold text-zinc-900 dark:text-white">{p.name}</h2>
              <Badge tone="neutral">{p.kind}</Badge>
              {p.opening_soon && <Badge tone="success">Applications open soon</Badge>}
            </div>
            <p className="mt-2 leading-relaxed text-zinc-700 dark:text-zinc-300">{p.what}</p>
            <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-[8rem_1fr]">
              {FIELDS.map(([key, label]) => (
                <div key={key} className="contents">
                  <dt className="font-medium text-zinc-500 dark:text-zinc-400">{label}</dt>
                  <dd className="leading-relaxed text-zinc-800 dark:text-zinc-200">{p[key] as string}</dd>
                </div>
              ))}
            </dl>
            <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-zinc-100 pt-3 text-xs text-zinc-500 dark:border-zinc-800 dark:text-zinc-400">
              <span>Checked on the official site on {p.last_verified}</span>
              {p.open_months.length > 0 &&
                (reminders ? (
                  <Button
                    size="sm"
                    variant={reminders.has(p.id) ? "ghost" : "secondary"}
                    icon={reminders.has(p.id) ? <BellRing className="size-3.5" /> : <Bell className="size-3.5" />}
                    onClick={() => toggle(p.id)}
                  >
                    {reminders.has(p.id) ? "Reminder on" : "Remind me before it opens"}
                  </Button>
                ) : (
                  <Link href="/login?next=/programs" className="inline-flex items-center gap-1 font-medium underline">
                    <Bell className="size-3" /> Sign in to get a reminder
                  </Link>
                ))}
              <a href={p.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 font-medium underline hover:text-zinc-900 dark:hover:text-white">
                Official page <ExternalLink className="size-3" />
              </a>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
