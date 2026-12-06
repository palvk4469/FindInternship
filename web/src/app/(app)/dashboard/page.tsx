"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  AlertCircle,
  ArrowRight,
  BarChart3,
  Bell,
  CheckCircle2,
  FileCheck2,
  Flame,
  MessageSquareReply,
  Send,
  Sparkles,
} from "lucide-react";

import { Badge, Button, Card } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Outreach } from "@/lib/outreach";
import type { ApplicationPage, JobPage, MatchPage, Onboarding, Watch } from "@/lib/types";

const CHECKLIST: { key: keyof Onboarding; title: string; body: string; href: string; optional?: boolean }[] = [
  { key: "resumes", title: "Upload your resume", body: "FindIntern fills in your details and preferences from it.", href: "/resumes" },
  { key: "profile", title: "Check your details", body: "Add anything your resume didn't include.", href: "/profile" },
  { key: "facts_confirmed", title: "Confirm your facts", body: "Review what FindIntern is allowed to say about you.", href: "/profile" },
  { key: "preferences", title: "Check your preferences", body: "Roles are suggested from your resume. Add cities and stipend.", href: "/preferences" },
  { key: "email", title: "Connect your email", body: "So applications come from your own address.", href: "/settings" },
  { key: "llm", title: "Add an AI key", body: "Smarter matching and tailored resumes. Gemini has a free tier.", href: "/settings", optional: true },
];

export default function DashboardPage() {
  const { user } = useAuth();
  const [matchCount, setMatchCount] = useState<number | null>(null);
  const [appCounts, setAppCounts] = useState<{ needs_action: number; sent: number } | null>(null);
  const [fresh, setFresh] = useState<{ newCount: number; seen: boolean; following: number } | null>(null);
  const [outreachStats, setOutreachStats] = useState<{ drafts: number; followups: number; replied: Outreach[] } | null>(null);

  useEffect(() => {
    Promise.all([api<JobPage>("/jobs", { query: { page_size: "1" } }), api<Watch[]>("/watches")])
      .then(([jobs, watches]) =>
        setFresh({ newCount: jobs.new_count, seen: jobs.seen_at !== null, following: watches.length }),
      )
      .catch(() => undefined);

    api<MatchPage>("/matches")
      .then((res) => setMatchCount(res.total))
      .catch(() => undefined);

    api<Outreach[]>("/outreach")
      .then((rows) => {
        setOutreachStats({
          drafts: rows.filter((r) => r.status === "draft").length,
          followups: rows.filter((r) => r.status === "sent" && r.followup_status === "ready").length,
          replied: rows.filter((r) => r.status === "replied"),
        });
      })
      .catch(() => undefined);

    Promise.all([
      api<ApplicationPage>("/applications", { query: { group: "needs_action" } }),
      api<ApplicationPage>("/applications", { query: { group: "sent" } }),
    ])
      .then(([needs, sent]) => {
        setAppCounts({
          needs_action: needs.counts.needs_action ?? needs.total,
          sent: sent.counts.sent ?? sent.total,
        });
      })
      .catch(() => undefined);
  }, []);

  if (!user) return null;
  const done = CHECKLIST.filter((c) => user.onboarding[c.key]).length;
  const ready = CHECKLIST.filter((c) => !c.optional).every((c) => user.onboarding[c.key]);

  return (
    <div className="flex flex-col gap-8">
      {/* Welcome Banner */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-zinc-900 dark:text-white">
            Dashboard
          </h1>
          <p className="mt-1 text-sm text-zinc-500 dark:text-zinc-400">
            {ready
              ? "You're all set. New matches appear as FindIntern finds them."
              : `Setup: ${done} of ${CHECKLIST.length} done.`}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Link href="/hiring-now">
            <Button size="sm" variant="secondary" icon={<Flame className="size-3.5 text-amber-500" />}>
              Hiring now
            </Button>
          </Link>
          <Link href="/outcomes">
            <Button size="sm" variant="secondary" icon={<BarChart3 className="size-3.5" />}>
              Outcomes
            </Button>
          </Link>
          <Link href="/matches">
            <Button size="sm" icon={<Sparkles className="size-3.5" />}>
              See your matches
            </Button>
          </Link>
        </div>
      </div>

      {fresh && (fresh.newCount > 0 || fresh.following === 0) && (
        <Link
          href={fresh.newCount > 0 ? "/jobs?new=1" : "/jobs"}
          className="flex flex-wrap items-center gap-4 rounded-2xl border border-indigo-200/70 bg-indigo-50/60 p-5 transition hover:border-indigo-300 dark:border-indigo-900/50 dark:bg-indigo-950/30"
        >
          <span className="flex size-10 items-center justify-center rounded-xl bg-indigo-500/15 text-indigo-600 dark:text-indigo-400">
            <Bell className="size-5" />
          </span>
          <div className="min-w-0 flex-1">
            <div className="font-semibold text-zinc-900 dark:text-white">
              {fresh.newCount > 0
                ? `${fresh.newCount.toLocaleString("en-IN")} new openings since your last visit`
                : "Hear about new internships first"}
            </div>
            <div className="text-xs text-zinc-600 dark:text-zinc-400">
              {fresh.following === 0
                ? "Follow the companies you want to work for and get an alert the moment they post."
                : `You follow ${fresh.following}. Alerts arrive as soon as a new job fits.`}
            </div>
          </div>
          <ArrowRight className="size-4 text-indigo-600 dark:text-indigo-400" />
        </Link>
      )}

      {/* Metrics Row */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {/* Metric 1 */}
        <div className="flex flex-col rounded-2xl border border-zinc-200/80 bg-white p-5 shadow-xs dark:border-zinc-800/80 dark:bg-zinc-900/60">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-zinc-500 dark:text-zinc-400 uppercase tracking-wider">Strong matches</span>
            <div className="flex size-8 items-center justify-center rounded-xl bg-indigo-500/10 text-indigo-600 dark:text-indigo-400">
              <Sparkles className="size-4" />
            </div>
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="font-mono text-2xl font-bold text-zinc-900 dark:text-white">
              {matchCount ?? "—"}
            </span>
            <span className="text-xs text-zinc-500 dark:text-zinc-400">to review</span>
          </div>
          <Link href="/matches" className="mt-3 inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:underline dark:text-indigo-400">
            View matches <ArrowRight className="size-3" />
          </Link>
        </div>

        {/* Metric 2 */}
        <div className="flex flex-col rounded-2xl border border-zinc-200/80 bg-white p-5 shadow-xs dark:border-zinc-800/80 dark:bg-zinc-900/60">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-zinc-500 dark:text-zinc-400 uppercase tracking-wider">Needs You</span>
            <div className="flex size-8 items-center justify-center rounded-xl bg-amber-500/10 text-amber-600 dark:text-amber-400">
              <AlertCircle className="size-4" />
            </div>
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="font-mono text-2xl font-bold text-zinc-900 dark:text-white">
              {appCounts?.needs_action ?? "—"}
            </span>
            <span className="text-xs text-zinc-500 dark:text-zinc-400">waiting for you</span>
          </div>
          <Link href="/applications" className="mt-3 inline-flex items-center gap-1 text-xs font-medium text-amber-600 hover:underline dark:text-amber-400">
            Open <ArrowRight className="size-3" />
          </Link>
        </div>

        {/* Metric 3 */}
        <div className="flex flex-col rounded-2xl border border-zinc-200/80 bg-white p-5 shadow-xs dark:border-zinc-800/80 dark:bg-zinc-900/60">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-zinc-500 dark:text-zinc-400 uppercase tracking-wider">Applied</span>
            <div className="flex size-8 items-center justify-center rounded-xl bg-emerald-500/10 text-emerald-600 dark:text-emerald-400">
              <Send className="size-4" />
            </div>
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="font-mono text-2xl font-bold text-zinc-900 dark:text-white">
              {appCounts?.sent ?? "—"}
            </span>
            <span className="text-xs text-zinc-500 dark:text-zinc-400">so far</span>
          </div>
          <Link href="/applications" className="mt-3 inline-flex items-center gap-1 text-xs font-medium text-emerald-600 hover:underline dark:text-emerald-400">
            See history <ArrowRight className="size-3" />
          </Link>
        </div>

        {/* Metric 4 */}
        <div className="flex flex-col rounded-2xl border border-zinc-200/80 bg-white p-5 shadow-xs dark:border-zinc-800/80 dark:bg-zinc-900/60">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-zinc-500 dark:text-zinc-400 uppercase tracking-wider">Your facts</span>
            <div className="flex size-8 items-center justify-center rounded-xl bg-blue-500/10 text-blue-600 dark:text-blue-400">
              <FileCheck2 className="size-4" />
            </div>
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="text-2xl font-bold text-zinc-900 dark:text-white">
              {user.onboarding.facts_confirmed ? "Confirmed" : "Not yet"}
            </span>
          </div>
          <Link href="/profile" className="mt-3 inline-flex items-center gap-1 text-xs font-medium text-blue-600 hover:underline dark:text-blue-400">
            Review facts <ArrowRight className="size-3" />
          </Link>
        </div>
      </div>

      {/* Outreach & Replies Pulse */}
      {outreachStats && (outreachStats.drafts > 0 || outreachStats.followups > 0 || outreachStats.replied.length > 0) && (
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-emerald-200/80 bg-emerald-50/50 p-5 dark:border-emerald-900/50 dark:bg-emerald-950/20">
          <div className="flex items-start gap-3">
            <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-emerald-500/15 text-emerald-600 dark:text-emerald-400">
              <MessageSquareReply className="size-5" />
            </span>
            <div>
              <p className="font-semibold text-zinc-900 dark:text-white">Outreach &amp; Replies</p>
              <p className="mt-0.5 text-xs text-zinc-600 dark:text-zinc-400">
                {outreachStats.replied.length > 0 && `${outreachStats.replied.length} replied · `}
                {outreachStats.followups > 0 && `${outreachStats.followups} follow-up${outreachStats.followups === 1 ? "" : "s"} ready · `}
                {outreachStats.drafts > 0 && `${outreachStats.drafts} draft${outreachStats.drafts === 1 ? "" : "s"} waiting`}
              </p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {outreachStats.replied[0] && (
              <Link href={`/prep?outreach=${outreachStats.replied[0].id}`}>
                <Button size="sm" variant="secondary">
                  Interview prep ({outreachStats.replied[0].company})
                </Button>
              </Link>
            )}
            <Link href="/outreach">
              <Button size="sm">Open Outreach</Button>
            </Link>
          </div>
        </div>
      )}

      {/* Getting Started Stepper */}
      <Card
        title="Getting started"
        description="Set these up once. You approve every application unless you turn on auto mode."
        actions={
          <span className="text-xs font-semibold font-mono text-zinc-500 dark:text-zinc-400">
            {done} of {CHECKLIST.length} done
          </span>
        }
      >
        <div className="mb-6 h-2 overflow-hidden rounded-full bg-zinc-100 dark:bg-zinc-800">
          <div
            className="h-full rounded-full bg-emerald-500 transition-all duration-300"
            style={{ width: `${(done / CHECKLIST.length) * 100}%` }}
          />
        </div>
        <ul className="flex flex-col divide-y divide-zinc-100 dark:divide-zinc-800/80">
          {CHECKLIST.map((item) => {
            const complete = user.onboarding[item.key];
            return (
              <li key={item.key} className="flex items-center gap-4 py-3.5 first:pt-0 last:pb-0">
                <span
                  className={`flex size-6 shrink-0 items-center justify-center rounded-full text-xs font-bold transition ${
                    complete
                      ? "bg-emerald-500 text-white"
                      : "border border-zinc-300 dark:border-zinc-700 text-zinc-500 dark:text-zinc-400"
                  }`}
                >
                  {complete ? <CheckCircle2 className="size-4" /> : ""}
                </span>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-sm text-zinc-900 dark:text-white">
                      {item.title}
                    </span>
                    {item.optional && <Badge tone="neutral">Optional</Badge>}
                  </div>
                  <div className="text-xs text-zinc-500 dark:text-zinc-400">{item.body}</div>
                </div>
                <Link
                  href={item.href}
                  className={`text-xs font-semibold px-3 py-1.5 rounded-lg border transition ${
                    complete
                      ? "border-zinc-200 text-zinc-600 hover:bg-zinc-50 dark:border-zinc-800 dark:text-zinc-400 dark:hover:bg-zinc-800"
                      : "border-zinc-900 bg-zinc-900 text-white hover:bg-zinc-800 dark:border-white dark:bg-white dark:text-zinc-900"
                  }`}
                >
                  {complete ? "Edit" : "Start"}
                </Link>
              </li>
            );
          })}
        </ul>
      </Card>
    </div>
  );
}
