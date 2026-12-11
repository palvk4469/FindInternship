"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { Bell, BellRing, BookmarkPlus, FileText, GraduationCap, Handshake, Search, Send } from "lucide-react";

import {
  CardAction,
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
import { HiringGuideView } from "@/components/features/hiring-guide";
import { Alert, Button, EmptyState, Modal } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import {
  CITY_OPTIONS,
  jobSortOptions,
  MAX_YEARS_OPTIONS,
  shownSort,
  JOB_STATUS_OPTIONS,
  LOOKING_FOR,
  SOURCE_NAMES,
  lookingForFrom,
  payOptions,
  readSearch,
} from "@/lib/format";
import type { Job, JobDetail, JobPage, Preferences, Watch } from "@/lib/types";

type Filters = {
  q: string;
  job_type: string;
  workplace: string;
  source: string;
  min_stipend: string;
  max_age_days: string;
  location: string;
  max_years: string;
  status: "open" | "closed" | "expired" | "all";
  sort: "relevance" | "newest" | "oldest" | "stipend" | "deadline" | "effort";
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
  location: "",
  max_years: "",
  status: "open",
  sort: "relevance",
  paid_only: false,
  company: "",
  since: "",
};

function JobDetails({ job, onClose }: { job: Job | null; onClose: () => void }) {
  const [detail, setDetail] = useState<JobDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    if (!job) return;
    let live = true;
    api<JobDetail>(`/jobs/${job.id}`)
      .then((d) => live && setDetail(d))
      .catch((err) => live && setError(errorMessage(err)));
    return () => {
      live = false;
      setDetail(null);
      setError(null);
    };
  }, [job]);
  return (
    <Modal isOpen={!!job} onClose={onClose} title={job ? `${job.role} · ${job.company}` : ""}>
      {job && (
        <Link
          href={`/prep?job=${job.id}`}
          className="mb-4 inline-flex items-center gap-1.5 rounded-full border border-separator px-3 py-1.5 text-xs font-semibold text-tint hover:bg-fill"
        >
          <GraduationCap className="size-3.5" /> Prep for this job
        </Link>
      )}
      <div className="text-sm leading-relaxed whitespace-pre-line text-zinc-700 dark:text-zinc-300">
        {error ?? (detail ? detail.description || "No full description provided." : "Loading description…")}
      </div>
      {detail?.hiring && (
        <section className="mt-6 border-t border-separator pt-5" aria-label={`How ${detail.hiring.name} hires`}>
          <h3 className="mb-3 text-[15px] font-semibold text-label">How {detail.hiring.name} hires</h3>
          <HiringGuideView guide={detail.hiring} />
        </section>
      )}
    </Modal>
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
  const [layout, setLayout] = useLayout("findintern:jobs-layout");
  const [showing, setShowing] = useState<Job | null>(null);
  const wantNew = useRef(false);
  const firstLoad = useRef(true);

  useEffect(() => {
    // Read links such as /jobs?new=1 (from alerts) or /jobs?company=Razorpay (from Following).
    const params = new URLSearchParams(window.location.search);
    wantNew.current = params.get("new") === "1";
    const company = params.get("company") ?? "";
    const q = params.get("q") ?? "";
    const type = params.get("type") ?? "";
    // Reading the URL is only possible after mounting, so this has to be an effect.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setQuery(q);
    if (company || q || type || wantNew.current) {
      setFilters({ ...NO_FILTERS, company, q, job_type: type });
    } else {
      // What the student is looking for comes from their preferences: no filter to set.
      void api<Preferences>("/preferences")
        .then((p) => lookingForFrom(p.job_types, p.experience_years))
        .catch(() => "internship" as const)
        .then((job_type) => setFilters({ ...NO_FILTERS, job_type, paid_only: true, max_age_days: "30" }));
    }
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
          if (k === "sort" && v === "relevance") continue;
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
          filters: {
            job_type: filters.job_type,
            workplace: filters.workplace,
            paid_only: filters.paid_only,
            min_stipend: filters.min_stipend ? Number(filters.min_stipend) : null,
            location: filters.location,
            max_years: filters.max_years ? Number(filters.max_years) : null,
          },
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
  const canSave = !!(filters.q || filters.company || filters.job_type || filters.workplace || filters.location || filters.max_years);
  const pages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  const goTo = (p: number) => {
    setPage(p);
    window.scrollTo({ top: 0, behavior: "smooth" });
  };
  const posted = POSTED_PILLS.some((o) => o.value === filters.max_age_days) ? filters.max_age_days : "";

  return (
    <div className="flex flex-col gap-5">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-zinc-900 dark:text-white">All jobs</h1>
        <p className="mt-1 text-sm text-zinc-500 dark:text-zinc-400">
          Every listing FindIntern has found, with duplicates across sites merged. Follow a company or save a
          search to hear about new jobs the moment they&apos;re found.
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

      <form
        className="glass flex flex-col gap-3 rounded-2xl border p-3 sm:p-4"
        onSubmit={(e) => {
          e.preventDefault();
          // "remote fresher react": the words that name a filter set it, the rest is searched.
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
            aria-label="Search jobs"
            className="field h-11 w-full rounded-full border pr-24 pl-10 text-sm outline-none"
            placeholder="Try: react fresher remote, or data intern Bengaluru"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <div className="absolute right-1.5">
            <Button type="submit" size="sm">Search</Button>
          </div>
        </div>
        <div className="-mx-3 flex items-center gap-2 overflow-x-auto px-3 [scrollbar-width:none] sm:mx-0 sm:flex-wrap sm:px-0">
          <ToolbarSelect
            label="Looking for"
            value={filters.job_type}
            onChange={(e) => set({ job_type: e.target.value, min_stipend: "", ...(e.target.value === "internship" ? { max_years: "" } : {}) })}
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
          <ToolbarSelect label="Source" value={filters.source} onChange={(e) => set({ source: e.target.value })}>
            <option value="">All sources</option>
            {Object.entries(SOURCE_NAMES).map(([v, l]) => (
              <option key={v} value={v}>{l}</option>
            ))}
          </ToolbarSelect>
          <ToolbarSelect label="Minimum pay" value={filters.min_stipend} onChange={(e) => set({ min_stipend: e.target.value })}>
            {payOptions(filters.job_type).map((o) => (
              <option key={o.value} value={o.value}>{o.label}</option>
            ))}
          </ToolbarSelect>
          <ToolbarSelect
            label="Status"
            value={filters.status === "open" ? "" : filters.status}
            onChange={(e) => set({ status: (e.target.value || "open") as Filters["status"] })}
          >
            {JOB_STATUS_OPTIONS.map((o) => (
              <option key={o.value} value={o.value === "open" ? "" : o.value}>{o.label}</option>
            ))}
          </ToolbarSelect>
          <ToolbarToggle label="Paid only" checked={filters.paid_only} onChange={(paid_only) => set({ paid_only })} />
          {canSave && (
            <Button type="button" size="sm" variant="ghost" icon={<BookmarkPlus className="size-3.5" />} onClick={saveSearch}>
              Save search
            </Button>
          )}
        </div>
      </form>

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex min-w-0 items-center gap-3">
          <span className="hidden text-[13px] font-medium text-label-2 lg:inline">Posted</span>
          <Segmented
            label="Posted within"
            options={POSTED_PILLS}
            value={posted}
            onChange={(max_age_days) => set({ max_age_days })}
          />
        </div>
        <div className="flex items-center gap-2">
          <span className="mr-auto text-[13px] text-label-2 tabular-nums sm:mr-1" aria-live="polite">
            {data ? (
              loading ? "Searching…" : (
                <>
                  <span className="font-semibold text-label">{data.total.toLocaleString("en-IN")}</span>{" "}
                  {data.total === 1 ? "job" : "jobs"}
                </>
              )
            ) : null}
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

      {!data && loading ? (
        <JobGridSkeleton layout={layout} />
      ) : data?.total === 0 ? (
        <EmptyState
          icon={<Search className="size-6" />}
          title="No job listings found"
          description="None of the jobs match your search and filters."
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
        <div className={loading ? "opacity-60 transition-opacity" : "transition-opacity"}>
          <JobGrid layout={layout}>
            {data?.items.map((job) => {
              const following = followed.has(job.company.toLowerCase());
              return (
                <JobCard
                  key={job.id}
                  job={job}
                  layout={layout}
                  isNew={isNew(job) || undefined}
                  actions={
                    <>
                      <CardAction label="Job details" onClick={() => setShowing(job)}>
                        <FileText className="size-4" />
                      </CardAction>
                      <CardAction
                        label={following ? `You follow ${job.company}` : `Follow ${job.company}: get an alert when it posts`}
                        onClick={() => void follow(job.company)}
                        active={following}
                        disabled={following}
                      >
                        {following ? <BellRing className="size-4" /> : <Bell className="size-4" />}
                      </CardAction>
                      <CardAction label="Reach out" href={`/outreach/new?job=${job.id}`}>
                        <Send className="size-4" />
                      </CardAction>
                      <CardAction label="Ask for a referral" href={`/referrals/new?job=${job.id}`}>
                        <Handshake className="size-4" />
                      </CardAction>
                    </>
                  }
                />
              );
            })}
          </JobGrid>
        </div>
      )}

      {data && <Pager page={page} pages={pages} onPage={goTo} />}
      <JobDetails job={showing} onClose={() => setShowing(null)} />
    </div>
  );
}
