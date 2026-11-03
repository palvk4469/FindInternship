"use client";

import { useCallback, useEffect, useState } from "react";

import { Alert, Badge, Button, Card, Select, Toggle } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { FLAG_LABELS, SOURCE_NAMES, formatPay, timeAgo } from "@/lib/format";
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
    <li className="rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="font-semibold">{job.role}</h3>
          <p className="text-sm text-zinc-600 dark:text-zinc-400">{job.company}</p>
        </div>
        <span className="text-xs text-zinc-500">{timeAgo(job.posted_at ?? job.first_seen)}</span>
      </div>
      <div className="mt-3 flex flex-wrap gap-2 text-xs">
        <Badge>{TYPES[job.job_type] ?? job.job_type}</Badge>
        {WORKPLACE[job.workplace] && <Badge>{WORKPLACE[job.workplace]}</Badge>}
        {job.location && job.workplace !== "remote" && <Badge>{job.location.length > 40 ? `${job.location.slice(0, 40)}…` : job.location}</Badge>}
        {pay && <Badge tone={job.stipend_min === 0 ? "warning" : "success"}>{pay}</Badge>}
        {job.duration_months && <Badge>{job.duration_months} months</Badge>}
        {job.flags.filter((f) => f !== "unpaid").map((f) => <Badge key={f} tone="error">⚠ {FLAG_LABELS[f] ?? f}</Badge>)}
      </div>
      {job.skills.length > 0 && <p className="mt-2 text-xs text-zinc-500">{job.skills.slice(0, 8).join(" · ")}</p>}
      <div className="mt-4 flex flex-wrap items-center gap-3 text-sm">
        <a href={job.url} target="_blank" rel="noreferrer" className="font-medium underline">
          View on {SOURCE_NAMES[job.source] ?? job.source}
        </a>
        {job.also_on.map((a) => (
          <a key={a.url} href={a.url} target="_blank" rel="noreferrer" className="text-zinc-500 underline">
            also on {SOURCE_NAMES[a.source] ?? a.source}
          </a>
        ))}
        <button onClick={toggle} className="ml-auto text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-white">
          {open ? "Hide details" : "Details"}
        </button>
      </div>
      {open && (
        <div className="mt-4 max-h-96 overflow-y-auto rounded-lg bg-zinc-50 p-4 text-sm whitespace-pre-line text-zinc-700 dark:bg-zinc-900 dark:text-zinc-300">
          {detail ? detail.description || "No description provided." : "Loading…"}
        </div>
      )}
    </li>
  );
}

export default function JobsPage() {
  const [filters, setFilters] = useState<Filters>({ q: "", job_type: "internship", workplace: "", source: "", paid_only: true });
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

  const set = (patch: Partial<Filters>) => { setFilters({ ...filters, ...patch }); setPage(1); };
  const pages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-semibold">Jobs</h1>
        <p className="mt-1 text-sm text-zinc-500">
          Every open listing FindIntern has found, with duplicates across sites merged. Personal matching comes next.
        </p>
      </div>
      <Card>
        <form
          className="flex flex-col gap-4"
          onSubmit={(e) => { e.preventDefault(); set({ q: query.trim() }); }}
        >
          <div className="flex gap-2">
            <input
              className="flex-1 rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-900"
              placeholder="Search roles, companies, skills… (e.g. python backend)"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            <Button type="submit">Search</Button>
          </div>
          <div className="grid gap-4 sm:grid-cols-3">
            <Select label="Type" value={filters.job_type} onChange={(e) => set({ job_type: e.target.value })}>
              <option value="">Any</option>
              {Object.entries(TYPES).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </Select>
            <Select label="Where" value={filters.workplace} onChange={(e) => set({ workplace: e.target.value })}>
              <option value="">Anywhere</option>
              <option value="remote">Remote</option>
              <option value="hybrid">Hybrid</option>
              <option value="onsite">On-site</option>
            </Select>
            <Select label="Source" value={filters.source} onChange={(e) => set({ source: e.target.value })}>
              <option value="">All sources</option>
              {Object.entries(SOURCE_NAMES).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </Select>
          </div>
          <Toggle label="Hide unpaid" checked={filters.paid_only} onChange={(paid_only) => set({ paid_only })} />
        </form>
      </Card>

      {error && <Alert tone="error">{error}</Alert>}
      {data && (
        <p className="text-sm text-zinc-500">
          {data.total.toLocaleString("en-IN")} job{data.total === 1 ? "" : "s"}
          {loading && " · updating…"}
        </p>
      )}
      {data?.total === 0 && (
        <Alert tone="info">No jobs match yet. Try fewer filters, or check the Sources page to see when listings were last fetched.</Alert>
      )}
      <ul className="flex flex-col gap-3">{data?.items.map((job) => <JobCard key={job.id} job={job} />)}</ul>
      {data && pages > 1 && (
        <div className="flex items-center justify-center gap-3">
          <Button variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</Button>
          <span className="text-sm text-zinc-500">Page {page} of {pages}</span>
          <Button variant="secondary" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</Button>
        </div>
      )}
    </div>
  );
}
