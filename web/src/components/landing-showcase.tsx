"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ArrowRight, ShieldCheck, ThumbsUp, Undo2, X } from "lucide-react";

import { JobCard, JobGrid, JobGridSkeleton } from "@/components/features/job-list";
import { ReviewCard, StarRow } from "@/components/features/reviews-board";
import { GlassButton } from "@/components/liquid-glass";
import { Badge } from "@/components/ui";
import { api } from "@/lib/api";
import type { Job, ReviewSummary } from "@/lib/types";

export function HeroActions() {
  return (
    <div className="mt-9 flex flex-wrap items-center justify-center gap-3.5">
      <GlassButton
        asChild
        material="tinted"
        size="lg"
        icon={<ArrowRight />}
        className="rounded-full bg-tint font-semibold text-white"
      >
        <Link href="/signup">Upload your resume</Link>
      </GlassButton>
      <GlassButton asChild material="clear" size="lg" className="rounded-full">
        <a href="#try">Try it without an account</a>
      </GlassButton>
    </div>
  );
}

export function GuardDemoCard() {
  return (
    <div className="flex flex-col gap-3 rounded-3xl border border-separator bg-surface p-5 shadow-sm">
        <div className="flex items-center justify-between border-b border-separator pb-3">
          <span className="text-[13px] font-semibold text-label">
            Truth check
          </span>
          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-[11px] font-medium text-emerald-700 dark:text-emerald-300">
            <ShieldCheck className="size-3" /> 1 made-up number removed
          </span>
        </div>
        <div className="rounded-xl bg-fill p-3.5">
          <p className="text-[12px] font-semibold text-label-2">Your confirmed fact</p>
          <p className="mt-1 text-sm text-zinc-800 dark:text-zinc-200">
            Wrote unit tests that cut production bugs
          </p>
        </div>
        <div className="rounded-xl border border-red-500/25 bg-red-500/10 p-3.5">
          <p className="flex items-center gap-1.5 text-xs font-medium text-red-700 dark:text-red-400">
            <X className="size-3.5" /> AI draft added an unconfirmed metric
          </p>
          <p className="mt-1 text-sm text-zinc-500 line-through dark:text-zinc-400">
            Wrote unit tests that cut production bugs by 40%
          </p>
        </div>
        <div className="rounded-xl border border-emerald-500/25 bg-emerald-500/10 p-3.5">
          <p className="flex items-center gap-1.5 text-xs font-medium text-emerald-700 dark:text-emerald-300">
            <Undo2 className="size-3.5" /> Kept on your PDF &amp; logged
          </p>
          <p className="mt-1 text-sm font-medium text-zinc-900 dark:text-white">
            Wrote unit tests that cut production bugs
          </p>
        </div>
    </div>
  );
}

export function FinalCtaButton() {
  return (
    <GlassButton
      asChild
      material="tinted"
      size="lg"
      icon={<ArrowRight />}
      className="rounded-full bg-tint font-semibold text-white"
    >
      <Link href="/signup">Upload your resume</Link>
    </GlassButton>
  );
}

type Stats = {
  internships: number;
  fresher_jobs?: number;
  experienced_jobs?: number;
  companies: number;
  sources: number;
};

/** Live numbers from this instance, so the landing page never claims more than it has. */
export function LiveStats() {
  const [stats, setStats] = useState<Stats | null>(null);
  useEffect(() => {
    api<Stats>("/public/stats").then(setStats).catch(() => undefined);
  }, []);
  const n = (v: number) => v.toLocaleString("en-IN");
  return (
    <p className="mt-6 min-h-5 text-sm text-label-3" aria-live="polite">
      {stats && (
        <>
          <strong className="font-semibold tabular-nums text-label-2">{n(stats.internships)}</strong> open internships
          {stats.fresher_jobs ? (
            <>
              , <strong className="font-semibold tabular-nums text-label-2">{n(stats.fresher_jobs)}</strong> fresher jobs
            </>
          ) : null}
          {stats.experienced_jobs ? (
            <>
              {" "}and <strong className="font-semibold tabular-nums text-label-2">{n(stats.experienced_jobs)}</strong>{" "}
              experienced roles
            </>
          ) : null}{" "}
          from <strong className="font-semibold tabular-nums text-label-2">{n(stats.companies)}</strong> companies,
          updated through the day
        </>
      )}
    </p>
  );
}

// The same filters as the /internships default, so both share one cached answer on the server.
const FRESH_QUERY = { job_type: "internship", max_age_days: "30", paid_only: "true" };

/** Six of the newest, one per company first, so one big board's batch doesn't fill the strip. */
function varied(jobs: Job[]): Job[] {
  const seen = new Set<string>();
  const first = jobs.filter((j) => !seen.has(j.company) && seen.add(j.company));
  return [...first, ...jobs.filter((j) => !first.includes(j))].slice(0, 6);
}

/** The newest internships, straight from the public list. Hidden if it can't load. */
export function FreshOpenings({ heading }: { heading: React.ReactNode }) {
  const [data, setData] = useState<{ items: Job[]; total: number } | null | "failed">(null);
  useEffect(() => {
    api<{ items: Job[]; total: number }>("/public/jobs", { query: FRESH_QUERY })
      .then((page) => setData(page.items.length ? page : "failed"))
      .catch(() => setData("failed"));
  }, []);
  if (data === "failed") return null;
  return (
    <section id="openings" aria-label="Fresh internships" className="mx-auto max-w-6xl scroll-mt-20 px-5 pt-20">
      <div className="flex flex-wrap items-end justify-between gap-4">
        {heading}
        <Link
          href="/internships"
          className="inline-flex items-center gap-1 text-sm font-semibold text-tint hover:underline"
        >
          {data ? `See all ${data.total.toLocaleString("en-IN")}` : "See all"} <ArrowRight className="size-4" />
        </Link>
      </div>
      <div className="mt-8 max-sm:[&_li:nth-child(n+4)]:hidden">
        {data ? (
          <JobGrid layout="grid">
            {varied(data.items).map((job) => (
              <JobCard key={job.id} job={job} layout="grid" />
            ))}
          </JobGrid>
        ) : (
          <JobGridSkeleton layout="grid" />
        )}
      </div>
    </section>
  );
}

/** Live community reviews preview shown on the landing page. */
export function LandingReviewsSection() {
  const [summary, setSummary] = useState<ReviewSummary | null>(null);

  useEffect(() => {
    api<ReviewSummary>("/reviews", { query: { page_size: "3", sort: "helpful" } })
      .then(setSummary)
      .catch(() => undefined);
  }, []);

  const total = summary?.total ?? 0;

  return (
    <section id="reviews" className="mx-auto max-w-6xl scroll-mt-20 px-5 py-20">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="max-w-2xl">
          <h2 className="text-3xl font-bold tracking-[-0.03em] text-label sm:text-5xl">
            What students say.
          </h2>
          <p className="mt-3 text-base leading-relaxed text-label-2 sm:text-lg">
            Only reviews from signed-in students. Nothing seeded.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {total > 0 && summary && (
            <div className="inline-flex items-center gap-2.5 rounded-full border border-separator bg-surface px-4 py-2 text-sm">
              <StarRow rating={Math.round(summary.average_rating)} />
              <span className="font-semibold tabular-nums text-label">
                {summary.average_rating.toFixed(1)}
              </span>
              <span className="text-label-3">·</span>
              <Badge tone="success">
                <ThumbsUp className="size-3" /> {summary.helpful_percent}% helpful
              </Badge>
            </div>
          )}
          <GlassButton asChild material="clear" size="md" icon={<ArrowRight />} className="rounded-full">
            <Link href="/reviews">{total > 0 ? "All reviews & rate" : "Leave the first review"}</Link>
          </GlassButton>
        </div>
      </div>

      {summary && summary.items.length > 0 ? (
        <div className="mt-10 grid gap-4 md:grid-cols-3">
          {summary.items.map((review) => (
            <ReviewCard key={review.id} review={review} />
          ))}
        </div>
      ) : (
        <div className="mt-10 flex flex-col items-center justify-between gap-4 rounded-3xl border border-separator bg-surface p-8 text-center sm:flex-row sm:text-left">
          <div>
            <p className="text-base font-semibold text-label">No reviews yet.</p>
            <p className="mt-1 text-sm text-label-2">
              Used FindIntern? Tell other students whether it helped.
            </p>
          </div>
          <GlassButton
            asChild
            material="tinted"
            size="md"
            className="shrink-0 rounded-full bg-tint font-semibold text-white"
          >
            <Link href="/reviews">Rate FindIntern</Link>
          </GlassButton>
        </div>
      )}
    </section>
  );
}
