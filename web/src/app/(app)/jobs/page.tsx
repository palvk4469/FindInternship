"use client";

import { useCallback, useEffect, useState } from "react";
import { AlertTriangle, ChevronDown, ChevronUp, ExternalLink, Search } from "lucide-react";

import { EffortBadge } from "@/components/features/effort-badge";
import { Alert, Badge, Button, Card, EmptyState, Select, Skeleton, Toggle } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { FLAG_LABELS, SOURCE_NAMES, formatPay, safeHref, timeAgo } from "@/lib/format";
import type { Job, JobDetail, JobPage } from "@/lib/types";

const WORKPLACE: Record<string, string> = { remote: "Remote", hybrid: "Hybrid", onsite: "On-site", unknown: "" };
const TYPES: Record<string, string> = { internship: "Internship", full_time: "Full-time", part_time: "Part-time", contract: "Contract" };

type Filters = { q: string; job_type: string; workplace: string; source: string; paid_only: boolean };

function JobCard({ job }: { job: Job }) {
  const [detail, setDetail] = useState<JobDetail | null>(null);
  const [open, setOpen] = useState(false);
  const pay = formatPay(job);

  async function toggle() {
    setOpen(!open);
    if (!detail) setDetail(await api<JobDetail>(`/jobs/${job.id}`));
  }

  return (
    <li className="rounded-2xl border border-zinc-200/80 bg-white p-5 shadow-xs transition-all duration-150 hover:border-zinc-300 dark:border-zinc-800/80 dark:bg-zinc-900/60 dark:hover:border-zinc-700">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <h3 className="text-base font-semibold text-zinc-900 dark:text-white leading-snug">
            {job.role}
          </h3>
          <p className="text-xs font-medium text-zinc-500 dark:text-zinc-400 mt-0.5">
            {[job.company, job.workplace === "remote" ? "" : job.location].filter(Boolean).join(" · ")}
          </p>
        </div>
        <span className="text-xs text-zinc-500 dark:text-zinc-400 font-mono">
          {timeAgo(job.posted_at ?? job.first_seen)}
        </span>
      </div>

      <div className="mt-3 flex flex-wrap gap-1.5 text-xs">
        <Badge tone="neutral">{TYPES[job.job_type] ?? job.job_type}</Badge>
        {WORKPLACE[job.workplace] && <Badge tone="neutral">{WORKPLACE[job.workplace]}</Badge>}
        <EffortBadge effort={job.effort} />
        {pay && <Badge tone={job.stipend_min === 0 ? "warning" : "success"}>{pay}</Badge>}
        {job.duration_months && <Badge tone="neutral">{job.duration_months} mo</Badge>}
        {job.flags
          .filter((f) => f !== "unpaid")
          .map((f) => (
            <Badge key={f} tone="error">
              <AlertTriangle className="size-3 mr-1 inline" /> {FLAG_LABELS[f] ?? f}
            </Badge>
          ))}
      </div>

      {job.skills.length > 0 && (
        <div className="mt-2.5 flex flex-wrap gap-1">
          {job.skills.slice(0, 8).map((s) => (
            <span
              key={s}
              className="rounded-md bg-zinc-100 px-2 py-0.5 text-[11px] text-zinc-600 dark:bg-zinc-800 dark:text-zinc-400"
            >
              {s}
            </span>
          ))}
        </div>
      )}

      <div className="mt-4 flex flex-wrap items-center gap-3 border-t border-zinc-100 pt-3 text-xs dark:border-zinc-800/80">
        <a
          href={safeHref(job.url)}
          target="_blank"
          rel="noreferrer"
          className="inline-flex items-center gap-1 font-medium text-zinc-700 hover:text-zinc-900 dark:text-zinc-300 dark:hover:text-white"
        >
          <span>View on {SOURCE_NAMES[job.source] ?? job.source}</span>
          <ExternalLink className="size-3" />
        </a>
        {job.also_on.map((a) => (
          <a
            key={a.url}
            href={safeHref(a.url)}
            target="_blank"
            rel="noreferrer"
            className="text-zinc-400 hover:underline"
          >
            also on {SOURCE_NAMES[a.source] ?? a.source}
          </a>
        ))}
        <button
          onClick={toggle}
          className="ml-auto inline-flex items-center gap-1 text-xs text-zinc-500 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-white"
        >
          <span>{open ? "Hide details" : "Job details"}</span>
          {open ? <ChevronUp className="size-3.5" /> : <ChevronDown className="size-3.5" />}
        </button>
      </div>

      {open && (
        <div className="mt-3 max-h-96 overflow-y-auto rounded-xl border border-zinc-200/60 bg-zinc-50/70 p-4 text-sm whitespace-pre-line leading-relaxed text-zinc-700 dark:border-zinc-800 dark:bg-zinc-950/60 dark:text-zinc-300">
          {detail ? detail.description || "No full description provided." : "Loading description…"}
        </div>
      )}
    </li>
  );
}

export default function JobsPage() {
  const [filters, setFilters] = useState<Filters>({
    q: "",
    job_type: "internship",
    workplace: "",
    source: "",
    paid_only: true,
  });
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<JobPage | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, string> = { page: String(page), page_size: "20" };
      for (const [k, v] of Object.entries(filters)) if (v) params[k] = String(v);
      setData(await api<JobPage>("/jobs", { query: params }));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [filters, page]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load();
  }, [load]);

  const set = (patch: Partial<Filters>) => {
    setFilters({ ...filters, ...patch });
    setPage(1);
  };
  const pages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-zinc-900 dark:text-white">
          All jobs
        </h1>
        <p className="mt-1 text-sm text-zinc-500 dark:text-zinc-400">
          Every open listing FindIntern has found, with duplicates across sites merged.
        </p>
      </div>

      <Card>
        <form
          className="flex flex-col gap-4"
          onSubmit={(e) => {
            e.preventDefault();
            set({ q: query.trim() });
          }}
        >
          <div className="relative flex items-center">
            <Search className="absolute left-3.5 size-4 text-zinc-500 dark:text-zinc-400" />
            <input
              aria-label="Search jobs"
              className="w-full rounded-xl border border-zinc-200 bg-white py-2.5 pl-10 pr-24 text-sm shadow-xs outline-none focus:border-zinc-900 focus:ring-2 focus:ring-zinc-900/10 dark:border-zinc-800 dark:bg-zinc-900/90 dark:focus:border-zinc-400"
              placeholder="Search by role, company, or skills (e.g. backend python react)…"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            <div className="absolute right-1.5">
              <Button type="submit" size="sm">Search</Button>
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-3">
            <Select label="Type" value={filters.job_type} onChange={(e) => set({ job_type: e.target.value })}>
              <option value="">Any type</option>
              {Object.entries(TYPES).map(([v, l]) => (
                <option key={v} value={v}>{l}</option>
              ))}
            </Select>
            <Select label="Where" value={filters.workplace} onChange={(e) => set({ workplace: e.target.value })}>
              <option value="">Anywhere</option>
              <option value="remote">Remote</option>
              <option value="hybrid">Hybrid</option>
              <option value="onsite">On-site</option>
            </Select>
            <Select label="Source" value={filters.source} onChange={(e) => set({ source: e.target.value })}>
              <option value="">All sources</option>
              {Object.entries(SOURCE_NAMES).map(([v, l]) => (
                <option key={v} value={v}>{l}</option>
              ))}
            </Select>
          </div>

          <div className="flex items-center justify-between border-t border-zinc-100 pt-3 dark:border-zinc-800/80">
            <Toggle label="Hide unpaid listings" checked={filters.paid_only} onChange={(paid_only) => set({ paid_only })} />
            {data && (
              <span className="font-mono text-xs text-zinc-500 dark:text-zinc-400">
                {loading ? "Searching…" : `${data.total.toLocaleString("en-IN")} total ${data.total === 1 ? "opening" : "openings"}`}
              </span>
            )}
          </div>
        </form>
      </Card>

      {error && <Alert tone="error">{error}</Alert>}

      {!data && loading ? (
        <div className="flex flex-col gap-3">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="flex flex-col gap-3 rounded-2xl border border-zinc-200/80 bg-white p-5 dark:border-zinc-800/80 dark:bg-zinc-900/60">
              <div className="flex items-start justify-between">
                <div className="flex flex-col gap-2 w-1/3">
                  <Skeleton className="h-5 w-full" />
                  <Skeleton className="h-4 w-2/3" />
                </div>
                <Skeleton className="h-4 w-16" />
              </div>
              <div className="flex gap-2">
                <Skeleton className="h-5 w-20 rounded-full" />
                <Skeleton className="h-5 w-16 rounded-full" />
                <Skeleton className="h-5 w-24 rounded-full" />
              </div>
            </div>
          ))}
        </div>
      ) : data?.total === 0 ? (
        <EmptyState
          icon={<Search className="size-6" />}
          title="No job listings found"
          description="None of the open jobs match your search and filters."
          action={
            <Button
              size="sm"
              variant="secondary"
              onClick={() => {
                setQuery("");
                setFilters({ q: "", job_type: "", workplace: "", source: "", paid_only: false });
                setPage(1);
              }}
            >
              Clear filters & search
            </Button>
          }
        />
      ) : (
        <ul className="flex flex-col gap-3">
          {data?.items.map((job) => (
            <JobCard key={job.id} job={job} />
          ))}
        </ul>
      )}

      {data && pages > 1 && (
        <div className="flex items-center justify-center gap-3 pt-4">
          <Button size="sm" variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>
            Previous
          </Button>
          <span className="text-xs font-mono text-zinc-500 dark:text-zinc-400">
            Page {page} of {pages}
          </span>
          <Button size="sm" variant="secondary" disabled={page >= pages} onClick={() => setPage(page + 1)}>
            Next
          </Button>
        </div>
      )}
    </div>
  );
}
