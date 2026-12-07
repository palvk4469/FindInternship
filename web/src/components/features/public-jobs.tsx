"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { AlertTriangle, BellRing, ExternalLink, Search } from "lucide-react";

import { EffortBadge } from "@/components/features/effort-badge";
import { SignalChip } from "@/components/features/signal-chip";
import { Alert, Badge, Button, EmptyState, Select, Skeleton, Toggle } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import {
  FLAG_LABELS,
  JOB_SORT_OPTIONS,
  POSTED_WITHIN_OPTIONS,
  SOURCE_NAMES,
  formatPay,
  safeHref,
  timeAgo,
} from "@/lib/format";
import type { Job } from "@/lib/types";

type Page = { items: Job[]; total: number; page: number; page_size: number };
type Stats = { open_jobs: number; internships: number; companies: number; new_today: number; sources: number };
type Filters = {
  q: string;
  job_type: string;
  workplace: string;
  max_age_days: string;
  sort: "newest" | "oldest" | "stipend" | "deadline" | "effort";
  paid_only: boolean;
};

const MAX_PAGE = 25;

function SignUpNudge() {
  return (
    <div className="flex flex-wrap items-center gap-4 rounded-2xl border border-indigo-200/70 bg-indigo-50/60 p-5 dark:border-indigo-900/50 dark:bg-indigo-950/30">
      <BellRing className="size-5 text-indigo-600 dark:text-indigo-400" />
      <p className="min-w-0 flex-1 text-sm text-zinc-700 dark:text-zinc-300">
        Get an alert the moment a company you follow posts, and see which internships fit your resume.
      </p>
      <Link href="/signup" className="rounded-full bg-tint px-3.5 py-2 text-sm font-medium text-white hover:bg-tint-hover pressable">
        Sign up free
      </Link>
    </div>
  );
}

export function PublicJobs() {
  const [filters, setFilters] = useState<Filters>({
    q: "",
    job_type: "internship",
    workplace: "",
    max_age_days: "30",
    sort: "newest",
    paid_only: true,
  });
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<Page | null>(null);
  const [stats, setStats] = useState<Stats | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const params: Record<string, string> = { page: String(page) };
      for (const [k, v] of Object.entries(filters)) {
        if (v === true) params[k] = "true";
        else if (typeof v === "string" && v !== "") {
          if (k === "sort" && v === "newest") continue;
          params[k] = v;
        }
      }
      setData(await api<Page>("/public/jobs", { query: params }));
    } catch (err) {
      setError(errorMessage(err));
    }
  }, [filters, page]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load();
  }, [load]);
  useEffect(() => {
    void api<Stats>("/public/stats").then(setStats).catch(() => undefined);
  }, []);

  const set = (patch: Partial<Filters>) => {
    setFilters({ ...filters, ...patch });
    setPage(1);
  };
  const pages = data ? Math.min(MAX_PAGE, Math.max(1, Math.ceil(data.total / data.page_size))) : 1;

  return (
    <div className="flex flex-col gap-5">
      {stats && (
        <p className="tabular-nums text-xs text-zinc-500 dark:text-zinc-400">
          {stats.internships.toLocaleString("en-IN")} open internships · {stats.companies.toLocaleString("en-IN")} companies ·{" "}
          {stats.new_today.toLocaleString("en-IN")} new in the last day · {stats.sources} sources
        </p>
      )}

      <form
        className="flex flex-col gap-3 rounded-2xl border border-separator p-4"
        onSubmit={(e) => {
          e.preventDefault();
          set({ q: query.trim() });
        }}
      >
        <div className="relative flex items-center">
          <Search className="absolute left-3.5 size-4 text-zinc-500" />
          <input
            aria-label="Search internships"
            className="w-full rounded-xl border field py-2.5 pl-10 pr-24 text-sm outline-none"
            placeholder="Role, company or skill (e.g. react, data, Bengaluru)…"
            maxLength={100}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <div className="absolute right-1.5"><Button type="submit" size="sm">Search</Button></div>
        </div>
        <div className="flex flex-wrap items-end gap-3">
          <div className="w-40">
            <Select label="Type" value={filters.job_type} onChange={(e) => set({ job_type: e.target.value })}>
              <option value="internship">Internships</option>
              <option value="">Any type</option>
              <option value="full_time">Full-time</option>
            </Select>
          </div>
          <div className="w-36">
            <Select label="Where" value={filters.workplace} onChange={(e) => set({ workplace: e.target.value })}>
              <option value="">Anywhere</option>
              <option value="remote">Remote</option>
              <option value="hybrid">Hybrid</option>
              <option value="onsite">On-site</option>
            </Select>
          </div>
          <div className="w-40">
            <Select
              label="Posted within"
              value={filters.max_age_days}
              onChange={(e) => set({ max_age_days: e.target.value })}
            >
              {POSTED_WITHIN_OPTIONS.map((o) => (
                <option key={o.value} value={o.value}>{o.label}</option>
              ))}
            </Select>
          </div>
          <div className="w-40">
            <Select
              label="Sort by"
              value={filters.sort}
              onChange={(e) => set({ sort: e.target.value as Filters["sort"] })}
            >
              {JOB_SORT_OPTIONS.map((o) => (
                <option key={o.value} value={o.value}>{o.label}</option>
              ))}
            </Select>
          </div>
          <Toggle label="Hide unpaid" checked={filters.paid_only} onChange={(paid_only) => set({ paid_only })} />
        </div>
      </form>

      {error && <Alert tone="error">{error}</Alert>}

      {!data && !error ? (
        <div className="flex flex-col gap-3">
          {[1, 2, 3, 4].map((i) => (
            <Skeleton key={i} className="h-28 rounded-2xl" />
          ))}
        </div>
      ) : data && data.total === 0 ? (
        <EmptyState
          icon={<Search className="size-5" />}
          title="No open listings match that search"
          description="Try widening your search terms or clearing the workplace/paid filters."
          action={
            <div className="flex flex-wrap justify-center gap-2">
              {filters.max_age_days && (
                <Button size="sm" variant="primary" onClick={() => set({ max_age_days: "" })}>
                  Include older listings
                </Button>
              )}
              <Button
                size="sm"
                variant="secondary"
                onClick={() => {
                  setQuery("");
                  setFilters({
                    q: "",
                    job_type: "internship",
                    workplace: "",
                    max_age_days: "",
                    sort: "newest",
                    paid_only: false,
                  });
                  setPage(1);
                }}
              >
                Clear filters
              </Button>
            </div>
          }
        />
      ) : null}
      <ul className="flex flex-col gap-3">
        {data?.items.map((job, i) => {
          const pay = formatPay(job);
          return (
            <li key={job.id} className="flex flex-col gap-3">
              {i === 5 && page === 1 && <SignUpNudge />}
              <div className="rounded-2xl border border-separator p-4">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="min-w-0">
                    <h2 className="font-semibold text-zinc-900 dark:text-white">{job.role}</h2>
                    <p className="text-xs text-zinc-500 dark:text-zinc-400">
                      {[job.company, job.workplace === "remote" ? "Remote" : job.location].filter(Boolean).join(" · ")}
                    </p>
                  </div>
                  <span className="tabular-nums text-xs text-zinc-500">{timeAgo(job.posted_at ?? job.first_seen)}</span>
                </div>
                <div className="mt-2 flex flex-wrap gap-1.5 text-xs">
                  <EffortBadge effort={job.effort} />
                  {pay && <Badge tone={job.stipend_min === 0 ? "warning" : "success"}>{pay}</Badge>}
                  {job.duration_months && <Badge tone="neutral">{job.duration_months} mo</Badge>}
                  {job.signal && <SignalChip signal={job.signal} />}
                  {job.flags
                    .filter((f) => f !== "unpaid")
                    .map((f) => (
                      <Badge key={f} tone="error">
                        <AlertTriangle className="mr-1 inline size-3" /> {FLAG_LABELS[f] ?? f}
                      </Badge>
                    ))}
                </div>
                <div className="mt-3 flex flex-wrap gap-3 text-xs">
                  <a href={safeHref(job.url)} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 font-medium text-zinc-700 hover:text-zinc-900 dark:text-zinc-300">
                    View on {SOURCE_NAMES[job.source] ?? job.source} <ExternalLink className="size-3" />
                  </a>
                  {job.also_on.map((a) => (
                    <a key={a.url} href={safeHref(a.url)} target="_blank" rel="noreferrer" className="text-zinc-400 hover:underline">
                      also on {SOURCE_NAMES[a.source] ?? a.source}
                    </a>
                  ))}
                </div>
              </div>
            </li>
          );
        })}
      </ul>

      {data && pages > 1 && (
        <div className="flex items-center justify-center gap-3">
          <Button size="sm" variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</Button>
          <span className="tabular-nums text-xs text-zinc-500">Page {page} of {pages}</span>
          <Button size="sm" variant="secondary" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</Button>
        </div>
      )}
      {data && page >= MAX_PAGE && <p className="text-center text-xs text-zinc-500">Search to see older listings.</p>}
      <SignUpNudge />
    </div>
  );
}
