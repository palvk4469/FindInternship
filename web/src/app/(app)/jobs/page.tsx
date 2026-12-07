"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { AlertTriangle, Bell, BellRing, BookmarkPlus, ChevronDown, ChevronUp, ExternalLink, Search, Send, Sparkle, Handshake } from "lucide-react";

import { EffortBadge } from "@/components/features/effort-badge";
import { SignalChip } from "@/components/features/signal-chip";
import { Alert, Badge, Button, Card, EmptyState, Select, Skeleton, Toggle } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import {
  FLAG_LABELS,
  JOB_SORT_OPTIONS,
  JOB_STATUS_OPTIONS,
  MIN_STIPEND_OPTIONS,
  POSTED_WITHIN_OPTIONS,
  SOURCE_NAMES,
  formatPay,
  safeHref,
  timeAgo,
} from "@/lib/format";
import type { Job, JobDetail, JobPage, Watch } from "@/lib/types";

const WORKPLACE: Record<string, string> = { remote: "Remote", hybrid: "Hybrid", onsite: "On-site", unknown: "" };
const TYPES: Record<string, string> = { internship: "Internship", full_time: "Full-time", part_time: "Part-time", contract: "Contract" };

type Filters = {
  q: string;
  job_type: string;
  workplace: string;
  source: string;
  min_stipend: string;
  max_age_days: string;
  status: "open" | "closed" | "expired" | "all";
  sort: "newest" | "oldest" | "stipend" | "deadline" | "effort";
  paid_only: boolean;
  company: string;
  since: string;
};

const NO_FILTERS: Filters = {
  q: "",
  job_type: "",
  workplace: "",
  source: "",
  min_stipend: "",
  max_age_days: "",
  status: "open",
  sort: "newest",
  paid_only: false,
  company: "",
  since: "",
};

function JobCard({
  job,
  isNew,
  following,
  onFollow,
}: {
  job: Job;
  isNew: boolean;
  following: boolean;
  onFollow: (company: string) => void;
}) {
  const [detail, setDetail] = useState<JobDetail | null>(null);
  const [open, setOpen] = useState(false);
  const pay = formatPay(job);

  async function toggle() {
    setOpen(!open);
    if (!detail) setDetail(await api<JobDetail>(`/jobs/${job.id}`));
  }

  return (
    <li className="rounded-2xl border glass p-5 glass-interactive">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <h3 className="text-base font-semibold text-zinc-900 dark:text-white leading-snug">
            {isNew && (
              <span className="mr-2 inline-flex translate-y-[-1px]">
                <Badge tone="brand">
                  <Sparkle className="size-3 mr-1 inline" /> New
                </Badge>
              </span>
            )}
            {job.role}
          </h3>
          <p className="text-xs font-medium text-zinc-500 dark:text-zinc-400 mt-0.5">
            {[job.company, job.workplace === "remote" ? "" : job.location].filter(Boolean).join(" · ")}
          </p>
        </div>
        <span className="text-xs text-zinc-500 dark:text-zinc-400 tabular-nums">
          {timeAgo(job.posted_at ?? job.first_seen)}
        </span>
      </div>

      <div className="mt-3 flex flex-wrap gap-1.5 text-xs">
        {job.status !== "open" && (
          <Badge tone={job.status === "expired" ? "warning" : "error"}>
            {job.status === "expired" ? "Expired" : "Closed"}
          </Badge>
        )}
        <Badge tone="neutral">{TYPES[job.job_type] ?? job.job_type}</Badge>
        {WORKPLACE[job.workplace] && <Badge tone="neutral">{WORKPLACE[job.workplace]}</Badge>}
        <EffortBadge effort={job.effort} />
        {pay && <Badge tone={job.stipend_min === 0 ? "warning" : "success"}>{pay}</Badge>}
        {job.duration_months && <Badge tone="neutral">{job.duration_months} mo</Badge>}
        {job.signal && <SignalChip signal={job.signal} />}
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
              className="rounded-md bg-fill-strong px-2 py-0.5 text-[11px] text-zinc-600 dark:text-zinc-400"
            >
              {s}
            </span>
          ))}
        </div>
      )}

      <div className="mt-4 flex flex-wrap items-center gap-3 border-t border-separator pt-3 text-xs">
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
          onClick={() => onFollow(job.company)}
          disabled={following}
          title={following ? `You follow ${job.company}` : `Get an alert when ${job.company} posts a new job`}
          className="inline-flex items-center gap-1 text-xs font-medium text-zinc-500 hover:text-zinc-900 disabled:cursor-default disabled:text-indigo-600 dark:text-zinc-400 dark:hover:text-white dark:disabled:text-indigo-400"
        >
          {following ? <BellRing className="size-3.5" /> : <Bell className="size-3.5" />}
          <span>{following ? "Following" : `Follow ${job.company}`}</span>
        </button>
        <Link
          href={`/outreach/new?job=${job.id}`}
          className="inline-flex items-center gap-1 text-xs font-medium text-zinc-500 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-white"
        >
          <Send className="size-3.5" /> Reach out
        </Link>
        <Link
          href={`/referrals/new?job=${job.id}`}
          className="inline-flex items-center gap-1 text-xs font-medium text-zinc-500 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-white"
        >
          <Handshake className="size-3.5" /> Ask for a referral
        </Link>
        <button
          onClick={toggle}
          className="ml-auto inline-flex items-center gap-1 text-xs text-zinc-500 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-white"
        >
          <span>{open ? "Hide details" : "Job details"}</span>
          {open ? <ChevronUp className="size-3.5" /> : <ChevronDown className="size-3.5" />}
        </button>
      </div>

      {open && (
        <div className="mt-3 max-h-96 overflow-y-auto rounded-xl border border-separator bg-fill p-4 text-sm whitespace-pre-line leading-relaxed text-zinc-700 dark:text-zinc-300">
          {detail ? detail.description || "No full description provided." : "Loading description…"}
        </div>
      )}
    </li>
  );
}

export default function JobsPage() {
  const [filters, setFilters] = useState<Filters | null>(null);
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<JobPage | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [watches, setWatches] = useState<Watch[]>([]);
  const [notice, setNotice] = useState<string | null>(null);
  // The previous visit, from the first load. Kept for the whole visit, because opening the page
  // marks everything listed now as seen.
  const [lastVisit, setLastVisit] = useState<{ seenAt: string | null; newCount: number } | null>(null);
  const wantNew = useRef(false);
  const firstLoad = useRef(true);

  useEffect(() => {
    // Read links such as /jobs?new=1 (from alerts) or /jobs?company=Razorpay (from Following).
    const params = new URLSearchParams(window.location.search);
    wantNew.current = params.get("new") === "1";
    const company = params.get("company") ?? "";
    const q = params.get("q") ?? "";
    // Reading the URL is only possible after mounting, so this has to be an effect.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setQuery(q);
    setFilters(
      company || q || wantNew.current
        ? { ...NO_FILTERS, company, q }
        : { ...NO_FILTERS, job_type: "internship", paid_only: true, max_age_days: "30" },
    );
    void api<Watch[]>("/watches").then(setWatches).catch(() => undefined);
  }, []);

  const load = useCallback(async () => {
    if (!filters) return;
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, string> = { page: String(page), page_size: "20" };
      for (const [k, v] of Object.entries(filters)) {
        if (v === true) params[k] = "true";
        else if (typeof v === "string" && v !== "") {
          if (k === "status" && v === "open") continue;
          if (k === "sort" && v === "newest") continue;
          params[k] = v;
        }
      }
      const result = await api<JobPage>("/jobs", { query: params });
      setData(result);
      if (firstLoad.current) {
        firstLoad.current = false;
        setLastVisit({ seenAt: result.seen_at, newCount: result.new_count });
        void api("/jobs/seen", { method: "POST" }).catch(() => undefined);
        if (wantNew.current && result.seen_at) setFilters({ ...filters, since: result.seen_at });
      }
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

  if (!filters) return null;

  const followed = new Set(watches.filter((w) => w.company && !w.query).map((w) => w.company.toLowerCase()));

  async function follow(company: string) {
    try {
      const watch = await api<Watch>("/watches", { json: { company } });
      setWatches((ws) => [watch, ...ws.filter((w) => w.id !== watch.id)]);
      setNotice(`Following ${watch.company}. You'll get an alert as soon as it posts a new job.`);
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  async function saveSearch() {
    if (!filters) return;
    try {
      const watch = await api<Watch>("/watches", {
        json: {
          company: filters.company,
          query: filters.q,
          filters: { job_type: filters.job_type, workplace: filters.workplace, paid_only: filters.paid_only },
        },
      });
      setWatches((ws) => [watch, ...ws.filter((w) => w.id !== watch.id)]);
      setNotice(`Saved “${watch.label}”. New jobs that fit it will be sent to you right away.`);
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  const set = (patch: Partial<Filters>) => {
    setFilters({ ...filters, ...patch });
    setPage(1);
  };
  const isNew = (job: Job) => !!lastVisit?.seenAt && job.first_seen > lastVisit.seenAt;
  const canSave = !!(filters.q || filters.company || filters.job_type || filters.workplace);
  const pages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-zinc-900 dark:text-white">
          All jobs
        </h1>
        <p className="mt-1 text-sm text-zinc-500 dark:text-zinc-400">
          Every open listing FindIntern has found, with duplicates across sites merged. Follow a
          company or save a search to hear about new jobs the moment they&apos;re found.
        </p>
      </div>

      {lastVisit?.seenAt && lastVisit.newCount > 0 && (
        <Alert tone="info">
          <span className="flex flex-wrap items-center gap-3">
            {filters.since
              ? `Showing the ${lastVisit.newCount.toLocaleString("en-IN")} openings found since your last visit.`
              : `${lastVisit.newCount.toLocaleString("en-IN")} new openings since your last visit.`}
            <button
              className="font-semibold underline"
              onClick={() => set({ since: filters.since ? "" : (lastVisit.seenAt ?? "") })}
            >
              {filters.since ? "Show all jobs" : "Show only new"}
            </button>
          </span>
        </Alert>
      )}
      {notice && <Alert tone="success">{notice}</Alert>}
      {filters.company && (
        <Alert tone="info">
          <span className="flex flex-wrap items-center gap-3">
            Jobs at {filters.company}.
            <button className="font-semibold underline" onClick={() => set({ company: "" })}>
              Show all companies
            </button>
          </span>
        </Alert>
      )}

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
              className="w-full rounded-xl border field py-2.5 pl-10 pr-24 text-sm outline-none"
              placeholder="Search by role, company, or skills (e.g. backend python react)…"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            <div className="absolute right-1.5">
              <Button type="submit" size="sm">Search</Button>
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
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
            <Select
              label="Posted within"
              value={filters.max_age_days}
              onChange={(e) => set({ max_age_days: e.target.value })}
            >
              {POSTED_WITHIN_OPTIONS.map((o) => (
                <option key={o.value} value={o.value}>{o.label}</option>
              ))}
            </Select>
            <Select
              label="Min pay"
              value={filters.min_stipend}
              onChange={(e) => set({ min_stipend: e.target.value })}
            >
              {MIN_STIPEND_OPTIONS.map((o) => (
                <option key={o.value} value={o.value}>{o.label}</option>
              ))}
            </Select>
            <Select
              label="Status"
              value={filters.status}
              onChange={(e) => set({ status: e.target.value as Filters["status"] })}
            >
              {JOB_STATUS_OPTIONS.map((o) => (
                <option key={o.value} value={o.value}>{o.label}</option>
              ))}
            </Select>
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

          <div className="flex items-center justify-between border-t border-separator pt-3">
            <div className="flex flex-wrap items-center gap-4">
              <Toggle label="Hide unpaid listings" checked={filters.paid_only} onChange={(paid_only) => set({ paid_only })} />
              {canSave && (
                <Button type="button" size="sm" variant="secondary" icon={<BookmarkPlus className="size-3.5" />} onClick={saveSearch}>
                  Save this search
                </Button>
              )}
            </div>
            {data && (
              <span className="tabular-nums text-xs text-zinc-500 dark:text-zinc-400">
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
            <div key={i} className="flex flex-col gap-3 rounded-2xl border glass p-5">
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
                  setFilters(NO_FILTERS);
                  setPage(1);
                }}
              >
                Clear filters & search
              </Button>
            </div>
          }
        />
      ) : (
        <ul className="flex flex-col gap-3">
          {data?.items.map((job) => (
            <JobCard
              key={job.id}
              job={job}
              isNew={isNew(job)}
              following={followed.has(job.company.toLowerCase())}
              onFollow={follow}
            />
          ))}
        </ul>
      )}

      {data && pages > 1 && (
        <div className="flex items-center justify-center gap-3 pt-4">
          <Button size="sm" variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>
            Previous
          </Button>
          <span className="text-xs tabular-nums text-zinc-500 dark:text-zinc-400">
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
