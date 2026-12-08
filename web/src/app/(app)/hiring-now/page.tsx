"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { AtSign, Bell, Check, Flame, Plus, Search, Send } from "lucide-react";

import { CompanyContacts } from "@/components/features/company-contacts";
import { SignalChip } from "@/components/features/signal-chip";
import { Alert, Badge, Button, Card, EmptyState, Select, Skeleton, Toggle } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { startOutreach } from "@/lib/outreach";
import type { Signal } from "@/lib/types";

type HiringCompany = {
  company: string;
  company_norm: string;
  signal: Signal;
  signals: number;
  student_friendly: boolean;
  open_jobs: number;
  internships: number;
  fresher_jobs: number;
  tracked: boolean;
  followed: boolean;
  contacts: number;
};

/** HN posts start with "Company | Role | Place"; the company is already the row title. */
function headline(title: string, company: string): string {
  let t = title.trim();
  const lower = t.toLowerCase();
  const name = company.trim().toLowerCase();
  if (name && lower.startsWith(name)) {
    const rest = t.slice(name.length).replace(/^\s*[|:–—-]\s*/, "");
    if (rest !== t.slice(name.length)) t = rest;
  }
  return t.replace(/\s*\|\s*/g, " · ");
}

const KINDS = [
  { value: "", label: "All signals" },
  { value: "funding", label: "Just raised money" },
  { value: "hiring", label: "Posted on Hacker News" },
];

export default function HiringNowPage() {
  const [kind, setKind] = useState("");
  const [days, setDays] = useState("30");
  const [q, setQ] = useState("");
  const [onlyOpen, setOnlyOpen] = useState(false);
  const [onlyContact, setOnlyContact] = useState(false);
  const [rows, setRows] = useState<HiringCompany[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [asked, setAsked] = useState<Set<string>>(new Set());
  const [open, setOpen] = useState<string | null>(null);
  const router = useRouter();

  async function reachOut(c: HiringCompany, contact?: { id: string }) {
    try {
      const id = await startOutreach({ company: c.company, contact_id: contact?.id });
      router.push(`/outreach?id=${id}`);
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  const load = useCallback(async () => {
    setError(null);
    try {
      setRows(await api<HiringCompany[]>("/signals", { query: { kind, days } }));
    } catch (err) {
      setError(errorMessage(err));
    }
  }, [kind, days]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load();
  }, [load]);

  async function follow(c: HiringCompany) {
    try {
      await api("/watches", { json: { company: c.company } });
      setRows((rs) => rs?.map((r) => (r.company_norm === c.company_norm ? { ...r, followed: true } : r)) ?? null);
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  async function askToTrack(c: HiringCompany) {
    try {
      await api("/suggestions", { json: { company: c.company } });
      setAsked((s) => new Set(s).add(c.company_norm));
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-zinc-900 dark:text-white">Hiring now</h1>
        <p className="mt-1 max-w-2xl text-sm text-zinc-500">
          Companies that just raised money or posted in Hacker News&apos; monthly &quot;Who is hiring?&quot; thread. Freshly
          funded startups hire before they advertise, so this is the best time to reach out. Companies with internships or
          fresher jobs open come first.
        </p>
      </div>

      <div className="flex flex-wrap items-end gap-3">
        <div className="flex flex-col gap-1.5 min-w-52 flex-1">
          <label htmlFor="signal-search" className="text-sm font-medium text-zinc-700 dark:text-zinc-300">Search</label>
          <div className="relative flex items-center">
            <Search className="absolute left-3.5 size-4 text-zinc-400" />
            <input
              id="signal-search"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Filter by company or news…"
              className="w-full rounded-xl border field py-2.5 pl-10 pr-3.5 text-sm outline-none"
            />
          </div>
        </div>
        <Select label="Signal" value={kind} onChange={(e) => setKind(e.target.value)}>
          {KINDS.map((k) => <option key={k.value} value={k.value}>{k.label}</option>)}
        </Select>
        <Select label="Period" value={days} onChange={(e) => setDays(e.target.value)}>
          <option value="7">Last 7 days</option>
          <option value="30">Last 30 days</option>
          <option value="90">Last 90 days</option>
        </Select>
      </div>

      <div className="flex flex-wrap items-center gap-5">
        <Toggle label="Has open roles" checked={onlyOpen} onChange={setOnlyOpen} />
        <Toggle label="Has published email" checked={onlyContact} onChange={setOnlyContact} />
      </div>

      {error && <Alert tone="error">{error}</Alert>}

      {rows === null ? (
        <div className="flex flex-col gap-3">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-24" />)}</div>
      ) : (() => {
        const needle = q.trim().toLowerCase();
        const visible = rows.filter((c) => {
          if (onlyOpen && c.open_jobs === 0) return false;
          if (onlyContact && c.contacts === 0) return false;
          if (needle && !c.company.toLowerCase().includes(needle) && !c.signal.title.toLowerCase().includes(needle)) {
            return false;
          }
          return true;
        });
        if (visible.length === 0) {
          return (
            <EmptyState
              icon={<Flame className="size-5" />}
              title={rows.length === 0 ? "No signals yet" : "No signals match your filters"}
              description={
                rows.length === 0
                  ? "FindIntern checks funding news and the Hacker News hiring thread every two hours. Check back soon."
                  : "Try clearing the search or filter toggles."
              }
            />
          );
        }
        return (
          <Card>
            <ul className="divide-y divide-separator">
              {visible.map((c) => (
              <li key={c.company_norm} className="flex flex-wrap items-start gap-4 py-4 first:pt-0 last:pb-0">
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-semibold text-zinc-900 dark:text-white">{c.company}</span>
                    {c.student_friendly && <Badge tone="success">Mentions interns or junior roles</Badge>}
                    {c.signals > 1 && <Badge tone="neutral">{c.signals} signals</Badge>}
                  </div>
                  <p className="mt-1 line-clamp-2 text-sm text-zinc-600 dark:text-zinc-400">{headline(c.signal.title, c.company)}</p>
                  <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
                    <SignalChip signal={c.signal} />
                    {c.open_jobs > 0 ? (
                      <Link href={`/jobs?company=${encodeURIComponent(c.company)}`} className="font-medium text-indigo-600 hover:underline dark:text-indigo-400">
                        {c.internships > 0 || c.fresher_jobs > 0
                          ? [
                              c.internships > 0 && `${c.internships} internship${c.internships === 1 ? "" : "s"}`,
                              c.fresher_jobs > 0 && `${c.fresher_jobs} fresher job${c.fresher_jobs === 1 ? "" : "s"}`,
                            ]
                              .filter(Boolean)
                              .join(" · ") + " open"
                          : `${c.open_jobs} open job${c.open_jobs === 1 ? "" : "s"}`}
                      </Link>
                    ) : c.tracked ? (
                      <span className="text-label-3">No open roles listed right now</span>
                    ) : c.signal.kind === "hiring" ? (
                      <span className="text-label-3">Roles are listed in the post</span>
                    ) : null}
                  </div>
                </div>
                <div className="flex flex-wrap gap-2 sm:shrink-0">
                  <Button
                    size="sm"
                    variant="ghost"
                    icon={<AtSign className="size-3.5" />}
                    onClick={() => setOpen(open === c.company_norm ? null : c.company_norm)}
                  >
                    {c.contacts > 0 ? `Contacts (${c.contacts})` : "Contacts"}
                  </Button>
                  {!c.tracked &&
                    (asked.has(c.company_norm) ? (
                      <Badge tone="neutral"><Check className="size-3" /> Asked</Badge>
                    ) : (
                      <Button size="sm" variant="ghost" icon={<Plus className="size-3.5" />} onClick={() => askToTrack(c)}>
                        Ask to track
                      </Button>
                    ))}
                  <Button
                    size="sm"
                    variant={c.followed ? "ghost" : "secondary"}
                    disabled={c.followed}
                    icon={c.followed ? <Check className="size-3.5" /> : <Bell className="size-3.5" />}
                    onClick={() => follow(c)}
                  >
                    {c.followed ? "Following" : "Follow"}
                  </Button>
                  <Button size="sm" icon={<Send className="size-3.5" />} onClick={() => reachOut(c)}>
                    Reach out
                  </Button>
                </div>
                {open === c.company_norm && (
                  <div className="basis-full">
                    <CompanyContacts company={c.company} companyNorm={c.company_norm} onPick={(contact) => reachOut(c, contact)} />
                  </div>
                )}
              </li>
            ))}
          </ul>
        </Card>
        );
      })()}
    </div>
  );
}
