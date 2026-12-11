"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { BellRing, Search } from "lucide-react";

import {
  JobCard,
  JobGrid,
  JobGridSkeleton,
  LayoutToggle,
  POSTED_PILLS,
  Pager,
  Segmented,
  ToolbarSelect,
  ToolbarToggle,
  useLayout,
} from "@/components/features/job-list";
import { Alert, Button, EmptyState } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { CITY_OPTIONS, jobSortOptions, LOOKING_FOR, MAX_YEARS_OPTIONS, readSearch, shownSort } from "@/lib/format";
import type { Job } from "@/lib/types";

type Page = { items: Job[]; total: number; page: number; page_size: number };
type Stats = {
  open_jobs: number;
  internships: number;
  fresher_jobs: number;
  experienced_jobs?: number;
  companies: number;
  new_today: number;
  sources: number;
};
type Filters = {
  q: string;
  job_type: string;
  workplace: string;
  max_age_days: string;
  location: string;
  max_years: string;
  sort: "relevance" | "newest" | "oldest" | "stipend" | "deadline" | "effort";
  paid_only: boolean;
};

const MAX_PAGE = 25;
// The landing page's FRESH_QUERY asks for the same default, so both share one cached answer.
const DEFAULT_FILTERS: Filters = {
  q: "",
  job_type: "internship",
  workplace: "",
  max_age_days: "30",
  location: "",
  max_years: "",
  sort: "relevance",
  paid_only: true,
};

function SignUpNudge() {
  return (
    <div className="flex flex-wrap items-center gap-4 rounded-2xl border border-indigo-200/70 bg-indigo-50/60 p-5 dark:border-indigo-900/50 dark:bg-indigo-950/30">
      <BellRing className="size-5 text-indigo-600 dark:text-indigo-400" />
      <p className="min-w-0 flex-1 text-sm text-zinc-700 dark:text-zinc-300">
        Get an alert the moment a company you follow posts, and see which internships and fresher jobs fit your resume.
      </p>
      <Link href="/signup" className="rounded-full bg-tint px-3.5 py-2 text-sm font-medium text-white hover:bg-tint-hover pressable">
        Sign up free
      </Link>
    </div>
  );
}

export function PublicJobs() {
  const [filters, setFilters] = useState<Filters>(DEFAULT_FILTERS);
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<Page | null>(null);
  const [stats, setStats] = useState<Stats | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [layout, setLayout] = useLayout("findintern:internships-layout");

  const load = useCallback(async () => {
    setError(null);
    setLoading(true);
    try {
      const params: Record<string, string> = { page: String(page) };
      for (const [k, v] of Object.entries(filters)) {
        if (v === true) params[k] = "true";
        else if (typeof v === "string" && v !== "") {
          if (k === "sort" && v === "relevance") continue;
          params[k] = v;
        }
      }
      setData(await api<Page>("/public/jobs", { query: params }));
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
  useEffect(() => {
    void api<Stats>("/public/stats").then(setStats).catch(() => undefined);
  }, []);

  const set = (patch: Partial<Filters>) => {
    setFilters({ ...filters, ...patch });
    setPage(1);
  };
  const pages = data ? Math.min(MAX_PAGE, Math.max(1, Math.ceil(data.total / data.page_size))) : 1;

  const goTo = (p: number) => {
    setPage(p);
    window.scrollTo({ top: 0, behavior: "smooth" });
  };
  const posted = POSTED_PILLS.some((o) => o.value === filters.max_age_days) ? filters.max_age_days : "";

  return (
    <div className="flex flex-col gap-5">
      {stats && (
        <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {(
            [
              ["Open internships", stats.internships],
              ["Fresher jobs", stats.fresher_jobs],
              ["Experienced roles", stats.experienced_jobs ?? 0],
              ["Companies", stats.companies],
              ["New today", stats.new_today],
              ["Sources", stats.sources],
            ] as const
          ).map(([label, n]) => (
            <div
              key={label}
              className={`glass rounded-2xl border px-4 py-3 ${["Sources", "Companies"].includes(label) ? "hidden sm:block" : ""}`}
            >
              <dt className="text-[12px] font-medium text-label-3">{label}</dt>
              <dd className="mt-0.5 text-xl font-semibold tracking-tight text-label tabular-nums">{n.toLocaleString("en-IN")}</dd>
            </div>
          ))}
        </dl>
      )}

      <form
        className="glass flex flex-col gap-3 rounded-2xl border p-3 sm:p-4"
        onSubmit={(e) => {
          e.preventDefault();
          // "remote fresher react" sets the filters and searches for "react".
          const read = readSearch(query);
          setQuery(read.q);
          set({
            q: read.q,
            ...(read.kind ? { job_type: read.kind } : {}),
            ...(read.remote ? { workplace: "remote" } : {}),
          });
        }}
      >
        <div className="relative flex items-center">
          <Search className="absolute left-3.5 size-4 text-label-3" />
          <input
            aria-label="Search internships and jobs"
            className="field h-11 w-full rounded-full border pr-24 pl-10 text-sm outline-none"
            placeholder="Try: react fresher remote, or data intern Bengaluru"
            maxLength={100}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <div className="absolute right-1.5"><Button type="submit" size="sm">Search</Button></div>
        </div>
        <div className="-mx-3 flex items-center gap-2 overflow-x-auto px-3 [scrollbar-width:none] sm:mx-0 sm:flex-wrap sm:px-0">
          <ToolbarSelect
            label="Looking for"
            value={filters.job_type}
            onChange={(e) => set({ job_type: e.target.value, ...(e.target.value === "internship" ? { max_years: "" } : {}) })}
          >
            {LOOKING_FOR.map((o) => (
              <option key={o.value} value={o.value}>{o.label}</option>
            ))}
          </ToolbarSelect>
          <ToolbarSelect label="City" value={filters.location} onChange={(e) => set({ location: e.target.value })}>
            {CITY_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>{o.label}</option>
            ))}
          </ToolbarSelect>
          {filters.job_type !== "internship" && (
            <ToolbarSelect label="Experience asked" value={filters.max_years} onChange={(e) => set({ max_years: e.target.value })}>
              {MAX_YEARS_OPTIONS.map((o) => (
                <option key={o.value} value={o.value}>{o.label}</option>
              ))}
            </ToolbarSelect>
          )}
          <ToolbarSelect label="Where" value={filters.workplace} onChange={(e) => set({ workplace: e.target.value })}>
            <option value="">Anywhere</option>
            <option value="remote">Remote</option>
            <option value="hybrid">Hybrid</option>
            <option value="onsite">On-site</option>
          </ToolbarSelect>
          <ToolbarToggle label="Paid only" checked={filters.paid_only} onChange={(paid_only) => set({ paid_only })} />
        </div>
      </form>

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <Segmented label="Posted within" options={POSTED_PILLS} value={posted} onChange={(max_age_days) => set({ max_age_days })} />
        <div className="flex items-center gap-2">
          <span className="mr-auto text-[13px] text-label-2 tabular-nums sm:mr-1" aria-live="polite">
            {data && (
              <>
                <span className="font-semibold text-label">{data.total.toLocaleString("en-IN")}</span>{" "}
                {data.total === 1 ? "listing" : "listings"}
              </>
            )}
          </span>
          <ToolbarSelect label="Sort by" value={shownSort(filters.sort, filters.q)} onChange={(e) => set({ sort: e.target.value as Filters["sort"] })}>
            {jobSortOptions(Boolean(filters.q.trim())).map((o) => (
              <option key={o.value} value={o.value}>{o.label}</option>
            ))}
          </ToolbarSelect>
          <LayoutToggle layout={layout} onChange={setLayout} />
        </div>
      </div>

      {error && <Alert tone="error">{error}</Alert>}

      {!data && !error ? (
        <JobGridSkeleton layout={layout} />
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
                  setFilters(DEFAULT_FILTERS);
                  setPage(1);
                }}
              >
                Clear filters
              </Button>
            </div>
          }
        />
      ) : (
        <div className={loading ? "opacity-60 transition-opacity" : "transition-opacity"}>
          <JobGrid layout={layout}>
            {data?.items.flatMap((job, i) => {
              const card = <JobCard key={job.id} job={job} layout={layout} />;
              return i === 6 && page === 1 ? [<li key="nudge" className="col-span-full list-none"><SignUpNudge /></li>, card] : [card];
            })}
          </JobGrid>
        </div>
      )}

      {data && <Pager page={page} pages={pages} onPage={goTo} />}
      {data && page >= MAX_PAGE && <p className="text-center text-xs text-zinc-500">Search to see older listings.</p>}
      <SignUpNudge />
    </div>
  );
}
