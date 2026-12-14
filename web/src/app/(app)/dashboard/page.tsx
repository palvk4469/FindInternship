"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { type ReactNode, useEffect, useState } from "react";
import {
  AlertCircle,
  ArrowRight,
  BarChart3,
  Bell,
  CheckCircle2,
  Mail,
  Flame,
  MessageSquareReply,
  Send,
  Sparkles,
} from "lucide-react";

import { AskBox } from "@/components/features/ask-box";
import { DidYouApply } from "@/components/features/did-you-apply";
import { StarNudge } from "@/components/features/star-nudge";
import { TelegramNudge } from "@/components/features/telegram-nudge";
import { Badge, Button, Card } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Outreach } from "@/lib/outreach";
import type { Application, ApplicationPage, JobPage, Match, MatchPage, Onboarding, Watch } from "@/lib/types";

const CHECKLIST: { key: keyof Onboarding; title: string; body: string; href: string; optional?: boolean }[] = [
  { key: "resumes", title: "Upload your resume", body: "FindIntern fills in your details and preferences from it.", href: "/resumes" },
  { key: "profile", title: "Check your details", body: "Add anything your resume didn't include.", href: "/profile" },
  { key: "facts_confirmed", title: "Confirm your facts", body: "Review what FindIntern is allowed to say about you.", href: "/profile" },
  { key: "preferences", title: "Check your preferences", body: "Roles are suggested from your resume. Add cities and minimum pay.", href: "/preferences" },
  { key: "email", title: "Connect your email", body: "So applications come from your own address.", href: "/settings" },
  { key: "llm", title: "Add an AI key", body: "Smarter matching and tailored resumes. Gemini has a free tier.", href: "/settings", optional: true },
];

export default function DashboardPage() {
  const { user } = useAuth();
  const router = useRouter();
  const [question, setQuestion] = useState("");
  const [examples, setExamples] = useState<string[]>([]);
  const [matchCount, setMatchCount] = useState<number | null>(null);
  const [topMatches, setTopMatches] = useState<Match[]>([]);
  const [appCounts, setAppCounts] = useState<{ needs_action: number; sent: number } | null>(null);
  const [handoffs, setHandoffs] = useState<Application[]>([]);
  const [fresh, setFresh] = useState<{ newCount: number; seen: boolean; following: number } | null>(null);
  const [outreachStats, setOutreachStats] = useState<{ drafts: number; followups: number; replied: Outreach[] } | null>(null);

  useEffect(() => {
    api<string[]>("/jobs/ask/examples").then(setExamples).catch(() => undefined);
    Promise.all([api<JobPage>("/jobs", { query: { page_size: "1" } }), api<Watch[]>("/watches")])
      .then(([jobs, watches]) =>
        setFresh({ newCount: jobs.new_count, seen: jobs.seen_at !== null, following: watches.length }),
      )
      .catch(() => undefined);

    api<MatchPage>("/matches")
      .then((res) => {
        setMatchCount(res.total);
        setTopMatches(res.items.slice(0, 5));
      })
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
        setHandoffs(needs.items.filter((a) => a.channel === "handoff"));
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

      <section aria-label="Ask for jobs" className="glass rounded-2xl border p-3 sm:p-4">
        <p className="mb-2 px-1 text-[15px] font-semibold text-label">What are you looking for?</p>
        <AskBox
          value={question}
          onChange={setQuestion}
          onAsk={(text) => text && router.push(`/jobs?ask=${encodeURIComponent(text)}`)}
          examples={examples}
        />
      </section>

      <DidYouApply
        items={handoffs}
        onDone={(id) => {
          setHandoffs((list) => list.filter((a) => a.id !== id));
          setAppCounts((c) => (c ? { ...c, needs_action: Math.max(0, c.needs_action - 1) } : c));
        }}
      />

      {topMatches.length > 0 && (
        <section aria-labelledby="best-matches" className="flex flex-col gap-3">
          <div className="flex items-baseline justify-between">
            <h2 id="best-matches" className="text-lg font-semibold text-label">Your best matches</h2>
            <Link href="/matches" className="text-sm font-medium text-tint">See all</Link>
          </div>
          <ul className="divide-y divide-separator overflow-hidden rounded-2xl border border-separator bg-fill">
            {topMatches.map((m) => (
              <li key={m.id}>
                <Link
                  href={`/matches?id=${m.id}`}
                  className="flex items-center gap-3 px-4 py-3 transition hover:bg-fill-strong"
                >
                  <span className="flex size-10 shrink-0 items-center justify-center rounded-full bg-tint/12 text-sm font-semibold tabular-nums text-tint">
                    {Math.round(m.score)}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-[15px] font-medium text-label">{m.job.role}</span>
                    <span className="block truncate text-xs text-label-3">
                      {m.job.company}
                      {m.job.location ? ` · ${m.job.location}` : ""}
                    </span>
                  </span>
                  <ArrowRight className="size-4 shrink-0 text-label-3" />
                </Link>
              </li>
            ))}
          </ul>
          <TelegramNudge />
        </section>
      )}

      <StarNudge enabled={(matchCount ?? 0) > 0} />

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
                : "Hear about new openings first"}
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
      <div className="stagger grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
        <Stat
          href="/matches"
          label="Top matches"
          value={matchCount}
          unit="to review"
          icon={<Sparkles className="size-4" />}
          tone="text-violet-600 dark:text-violet-400 bg-violet-500/12"
        />
        <Stat
          href="/applications"
          label="Needs you"
          value={appCounts?.needs_action ?? null}
          unit="waiting"
          icon={<AlertCircle className="size-4" />}
          tone="text-amber-600 dark:text-amber-400 bg-amber-500/12"
        />
        <Stat
          href="/applications"
          label="Applied"
          value={appCounts?.sent ?? null}
          unit="so far"
          icon={<Send className="size-4" />}
          tone="text-emerald-600 dark:text-emerald-400 bg-emerald-500/12"
        />
        <Stat
          href="/outreach"
          label="Cold emails"
          value={outreachStats ? outreachStats.drafts : null}
          unit={outreachStats && outreachStats.replied.length > 0 ? `drafts · ${outreachStats.replied.length} replied` : "drafts"}
          icon={<Mail className="size-4" />}
          tone="text-blue-600 dark:text-blue-400 bg-blue-500/12"
        />
      </div>

      {/* Outreach & Replies Pulse */}
      {outreachStats && (outreachStats.followups > 0 || outreachStats.replied.length > 0) && (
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
          <span className="text-xs font-semibold tabular-nums text-zinc-500 dark:text-zinc-400">
            {done} of {CHECKLIST.length} done
          </span>
        }
      >
        <div className="mb-6 h-2 overflow-hidden rounded-full bg-fill-strong">
          <div
            className="h-full rounded-full bg-emerald-500 transition-all duration-300"
            style={{ width: `${(done / CHECKLIST.length) * 100}%` }}
          />
        </div>
        <ul className="flex flex-col divide-y divide-separator">
          {CHECKLIST.map((item) => {
            const complete = user.onboarding[item.key];
            return (
              <li key={item.key} className="flex items-center gap-4 py-3.5 first:pt-0 last:pb-0">
                <span
                  className={`flex size-6 shrink-0 items-center justify-center rounded-full text-xs font-bold transition ${
                    complete
                      ? "bg-emerald-500 text-white"
                      : "border border-separator text-zinc-500 dark:text-zinc-400"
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
                      ? "border-separator text-zinc-600 hover:bg-fill dark:text-zinc-400"
                      : "border-transparent bg-tint text-white hover:bg-tint-hover "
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

function Stat({
  href,
  label,
  value,
  unit,
  icon,
  tone,
}: {
  href: string;
  label: string;
  value: number | null;
  unit: string;
  icon: ReactNode;
  tone: string;
}) {
  return (
    <Link
      href={href}
      className="group flex flex-col gap-3 rounded-3xl border glass glass-interactive p-4 sm:p-5"
    >
      <div className="flex items-center gap-2">
        <span className={`flex size-7 items-center justify-center rounded-full ${tone}`}>{icon}</span>
        <span className="text-[13px] font-semibold text-label-2">{label}</span>
        <ArrowRight className="ml-auto size-3.5 text-label-3 transition-transform duration-300 ease-spring group-hover:translate-x-0.5" />
      </div>
      <div className="flex items-baseline gap-1.5">
        <span className="text-[34px] leading-none font-bold tracking-tight tabular-nums text-label">
          {value === null ? "–" : value.toLocaleString("en-IN")}
        </span>
        <span className="truncate text-[13px] text-label-2">{unit}</span>
      </div>
    </Link>
  );
}
