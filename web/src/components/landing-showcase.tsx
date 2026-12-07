"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ArrowRight, CheckCircle2, ShieldCheck, Sparkles, Star, ThumbsUp, Undo2, X } from "lucide-react";

import { JobCard, JobGrid, JobGridSkeleton } from "@/components/features/job-list";
import { ReviewCard, StarRow } from "@/components/features/reviews-board";
import { GlassButton, GlassCard } from "@/components/liquid-glass";
import { Badge, ScoreGauge } from "@/components/ui";
import { api } from "@/lib/api";
import { REPO_URL } from "@/lib/site";
import type { Job, ReviewSummary } from "@/lib/types";

export function HeroActions() {
  return (
    <div className="mt-8 flex flex-col items-start gap-3">
      <div className="flex flex-wrap items-center gap-3.5">
        <GlassButton
          asChild
          material="tinted"
          size="lg"
          icon={<ArrowRight />}
          className="rounded-full bg-tint font-semibold text-white"
        >
          <a href="#try">See my matches, free</a>
        </GlassButton>
        <GlassButton
          asChild
          material="clear"
          size="lg"
          className="rounded-full"
        >
          <Link href="/internships">Browse internships</Link>
        </GlassButton>
      </div>
      <a
        href={REPO_URL}
        target="_blank"
        rel="noreferrer"
        className="inline-flex items-center gap-1.5 pl-1 text-xs font-medium text-label-2 hover:text-label"
      >
        <Star className="size-3.5 fill-amber-400 text-amber-400" />
        <span>100% open source — if you find it useful, drop a star on GitHub</span>
        <ArrowRight className="size-3" />
      </a>
    </div>
  );
}

export function HeroPreviewCard() {
  return (
    <div className="relative">
      <GlassCard
        blur={6}
        tint={0.78}
        className="relative overflow-visible! rounded-3xl p-6"
      >
        <span className="absolute -top-3 right-5 z-10 inline-flex items-center gap-1 rounded-full bg-emerald-600 px-3 py-1 text-[11px] font-semibold text-white shadow-md dark:bg-emerald-500 dark:text-zinc-950">
          <CheckCircle2 className="size-3" /> 88% fit
        </span>

        <div className="flex items-center justify-between border-b border-separator pb-3.5">
          <div className="flex items-center gap-1.5">
            <span className="size-2.5 rounded-full bg-zinc-300 dark:bg-white/20" />
            <span className="size-2.5 rounded-full bg-zinc-300 dark:bg-white/20" />
            <span className="size-2.5 rounded-full bg-zinc-300 dark:bg-white/20" />
          </div>
          <span className="text-[12px] font-medium text-label-2">Your match</span>
          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-700 dark:text-emerald-300">
            Email · ~1 min
          </span>
        </div>

        <div className="mt-5 flex items-start gap-4">
          <ScoreGauge score={88} size={56} />
          <div className="min-w-0 flex-1">
            <p className="text-base font-semibold tracking-tight text-zinc-900 dark:text-white">
              Backend Developer Intern
            </p>
            <p className="mt-0.5 text-sm text-zinc-600 dark:text-zinc-300">
              Acme Labs · Bengaluru · ₹25,000/mo
            </p>
          </div>
        </div>

        <p className="mt-4 rounded-xl border glass p-3 text-sm leading-relaxed text-zinc-700 dark:text-zinc-200">
          Strong fit on Python and FastAPI APIs. Mention your Campus Connect throughput; Docker is listed as a nice-to-have.
        </p>

        <ul className="mt-4 flex flex-col gap-2 text-sm">
          <li className="flex items-center gap-2 text-emerald-700 dark:text-emerald-400">
            <CheckCircle2 className="size-4 shrink-0" />
            <span>Built REST APIs with FastAPI &amp; PostgreSQL</span>
          </li>
          <li className="flex items-center gap-2 text-emerald-700 dark:text-emerald-400">
            <CheckCircle2 className="size-4 shrink-0" />
            <span>Matches 2026 graduation batch criteria</span>
          </li>
          <li className="flex items-center gap-2 text-zinc-500 dark:text-zinc-400">
            <span className="flex size-4 shrink-0 items-center justify-center text-xs">–</span>
            <span>No Docker listed on confirmed facts</span>
          </li>
        </ul>

        <div className="mt-5 flex flex-wrap items-center gap-2 border-t border-separator pt-4">
          <span className="rounded-full bg-tint px-3.5 py-2 text-xs font-semibold text-white pressable">
            Prepare email
          </span>
          <span className="rounded-full border border-separator px-3.5 py-2 text-xs font-semibold text-zinc-700 dark:text-zinc-200">
            View resume diff
          </span>
          <span className="ml-auto text-[12px] text-label-2">
            You approve every send
          </span>
        </div>
      </GlassCard>
    </div>
  );
}

export function GuardDemoCard() {
  return (
    <div className="relative">
      <GlassCard blur={5} tint={0.82} className="relative flex flex-col gap-3 rounded-2xl p-5">
        <div className="flex items-center justify-between border-b border-separator pb-3">
          <span className="text-[13px] font-semibold text-label">
            Truth check
          </span>
          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-[11px] font-medium text-emerald-700 dark:text-emerald-300">
            <ShieldCheck className="size-3" /> 1 hallucination reverted
          </span>
        </div>
        <div className="rounded-xl border glass p-3.5">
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
      </GlassCard>
    </div>
  );
}

export function FinalCtaButton() {
  return (
    <GlassButton
      asChild
      material="tinted"
      size="lg"
      icon={<Sparkles />}
      className="rounded-full bg-tint font-semibold text-white"
    >
      <Link href="/signup">Get started free</Link>
    </GlassButton>
  );
}

type Stats = { internships: number; companies: number; sources: number };

/** Live numbers from this instance, so the landing page never claims more than it has. */
export function LiveStats() {
  const [stats, setStats] = useState<Stats | null>(null);
  useEffect(() => {
    api<Stats>("/public/stats").then(setStats).catch(() => undefined);
  }, []);
  const items = stats
    ? [
        { n: stats.internships, label: "open internships" },
        { n: stats.companies, label: "companies hiring" },
        { n: stats.sources, label: "job sources" },
      ]
    : null;
  return (
    <dl className="grid grid-cols-3 gap-3 sm:gap-6" aria-live="polite">
      {(items ?? [0, 1, 2].map(() => null)).map((it, i) => (
        <div key={i} className="flex flex-col">
          <dt className="sr-only">{it?.label ?? "Loading"}</dt>
          <dd className="text-2xl font-bold tracking-tight tabular-nums text-label sm:text-3xl">
            {it ? it.n.toLocaleString("en-IN") : <span className="inline-block h-7 w-14 animate-shimmer rounded-lg bg-fill-strong" />}
          </dd>
          <dd className="text-[13px] text-label-2">{it?.label ?? "\u00a0"}</dd>
        </div>
      ))}
    </dl>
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
          <p className="mb-2.5 text-[15px] font-semibold text-tint">Community reviews</p>
          <h2 className="text-3xl font-bold tracking-[-0.025em] text-label sm:text-4xl">
            Rated by students actually using it
          </h2>
          <p className="mt-3 text-base leading-relaxed text-label-2">
            Every review comes from a verified account—stars, whether FindIntern actually helped, and what worked.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {total > 0 && summary && (
            <div className="inline-flex items-center gap-2.5 rounded-full border glass px-4 py-2 text-sm">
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
        <div className="mt-10 flex flex-col items-center justify-between gap-4 rounded-3xl border glass p-8 text-center sm:flex-row sm:text-left">
          <div className="flex items-center gap-4">
            <span className="flex size-12 shrink-0 items-center justify-center rounded-2xl bg-amber-500/15 text-amber-500">
              <Star className="size-6 fill-amber-400 text-amber-400" />
            </span>
            <div>
              <p className="text-base font-semibold text-label">No seeded testimonials—only real reviews</p>
              <p className="mt-1 text-sm text-label-2">
                Tried matching, resume tailoring, or cold outreach on this instance? Share your rating and tell peers if it helped.
              </p>
            </div>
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
