"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import {
  Code2,
  ArrowLeft,
  BookOpen,
  Check,
  ExternalLink,
  HelpCircle,
  ListOrdered,
  MessageSquare,
  Minus,
  Newspaper,
  Sparkles,
} from "lucide-react";

import { HiringGuideView } from "@/components/features/hiring-guide";
import { Alert, Badge, Button, Card, ScoreGauge, Skeleton } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { safeHref, timeAgo } from "@/lib/format";
import type { PrepPack } from "@/lib/types";

function PrepContent() {
  const params = useSearchParams();
  const outreach = params.get("outreach");
  const application = params.get("application");
  const job = params.get("job");

  const [pack, setPack] = useState<PrepPack | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const query: Record<string, string> = {};
    if (outreach) query.outreach = outreach;
    else if (application) query.application = application;
    else if (job) query.job = job;
    else {
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setError("Open prep from a replied application, outreach email, or job.");
      return;
    }
    setError(null);
    api<PrepPack>("/prep", { query })
      .then(setPack)
      .catch((err) => setError(errorMessage(err)));
  }, [outreach, application, job]);

  const backHref = outreach ? `/outreach?id=${outreach}` : application ? "/applications" : "/jobs";

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <Link
            href={backHref}
            className="mb-2 inline-flex items-center gap-1.5 text-xs font-medium text-zinc-500 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-white"
          >
            <ArrowLeft className="size-3.5" />
            <span>Back</span>
          </Link>
          <h1 className="text-2xl font-bold tracking-tight text-zinc-900 dark:text-white">
            {pack ? `Interview prep: ${pack.company}` : "Interview prep"}
          </h1>
          <p className="mt-1 text-sm text-zinc-500 dark:text-zinc-400">
            {pack?.role
              ? `${pack.role} · Built strictly from your confirmed facts, the listing, and public news.`
              : "Built strictly from your confirmed facts and what we know about the company."}
          </p>
        </div>

        {pack?.job_url && (
          <a href={safeHref(pack.job_url)} target="_blank" rel="noreferrer">
            <Button size="sm" variant="secondary" icon={<ExternalLink className="size-3.5" />}>
              View job listing
            </Button>
          </a>
        )}
      </div>

      {error && <Alert tone="error">{error}</Alert>}

      {!pack && !error && (
        <div className="flex flex-col gap-4">
          <Skeleton className="h-32 rounded-2xl" />
          <Skeleton className="h-48 rounded-2xl" />
          <Skeleton className="h-48 rounded-2xl" />
        </div>
      )}

      {pack && (
        <>
          {/* Company context + Skill fit */}
          <div className="grid gap-4 md:grid-cols-2">
            <Card
              title="What the company is doing"
              description={`${pack.open_roles} open role${pack.open_roles === 1 ? "" : "s"} tracked for ${pack.company}.`}
              icon={<Newspaper className="size-5 text-violet-500" />}
            >
              {pack.news.length === 0 ? (
                <p className="text-sm text-zinc-500 dark:text-zinc-400">
                  No recent funding or Hacker News signals in the past year. Read their product page and changelog before the call.
                </p>
              ) : (
                <ul className="flex flex-col gap-3">
                  {pack.news.map((n) => (
                    <li key={n.url} className="rounded-xl border border-separator bg-fill p-3 text-sm">
                      <a
                        href={safeHref(n.url)}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-start gap-1.5 font-medium text-zinc-900 hover:underline dark:text-white"
                      >
                        <span>{n.title}</span>
                        <ExternalLink className="mt-0.5 size-3.5 shrink-0 text-zinc-400" />
                      </a>
                      <div className="mt-1 flex items-center gap-2 text-xs text-zinc-500">
                        <Badge tone={n.kind === "funding" ? "brand" : "neutral"}>{n.source}</Badge>
                        <span>{timeAgo(n.published_at)}</span>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </Card>

            <Card
              title="How your facts fit this role"
              description="Matched and missing technologies from your confirmed profile."
              icon={<Sparkles className="size-5 text-emerald-500" />}
            >
              {pack.coverage === null && pack.matched.length === 0 && pack.missing.length === 0 ? (
                <p className="text-sm text-zinc-500 dark:text-zinc-400">
                  No specific job description attached to this email. Review your strongest stories below and keep answers grounded in real numbers.
                </p>
              ) : (
                <div className="flex flex-col gap-4">
                  {pack.coverage !== null && (
                    <div className="flex items-center gap-4">
                      <ScoreGauge score={pack.coverage} size={56} />
                      <div className="text-sm text-zinc-600 dark:text-zinc-300">
                        Your confirmed facts cover <strong>{pack.matched.length}</strong> of{" "}
                        <strong>{pack.matched.length + pack.missing.length}</strong> technologies mentioned.
                      </div>
                    </div>
                  )}
                  {pack.matched.length > 0 && (
                    <div>
                      <p className="mb-1.5 text-[13px] font-semibold text-zinc-500">You have</p>
                      <div className="flex flex-wrap gap-1.5">
                        {pack.matched.map((s) => (
                          <Badge key={s} tone="success">
                            <Check className="size-3" /> {s}
                          </Badge>
                        ))}
                      </div>
                    </div>
                  )}
                  {pack.missing.length > 0 && (
                    <div>
                      <p className="mb-1.5 text-[13px] font-semibold text-zinc-500">Not on your profile yet</p>
                      <div className="flex flex-wrap gap-1.5">
                        {pack.missing.map((s) => (
                          <Badge key={s} tone="warning">
                            <Minus className="size-3" /> {s}
                          </Badge>
                        ))}
                      </div>
                      <p className="mt-2 text-xs text-zinc-500 dark:text-zinc-400">
                        Be honest if asked — explain the closest tool you have used and how you would ramp up.
                      </p>
                    </div>
                  )}
                </div>
              )}
            </Card>
          </div>

          {/* Top Stories */}
          <Card
            title="Your strongest stories for this call"
            description="Picked from your confirmed projects and experience, prioritized by relevance and measurable results."
            icon={<BookOpen className="size-5 text-indigo-500" />}
          >
            {pack.stories.length === 0 ? (
              <p className="text-sm text-zinc-500 dark:text-zinc-400">
                Add bullet points to your projects or experience on the{" "}
                <Link href="/profile" className="font-medium underline">Profile</Link> page to generate tailored talking points.
              </p>
            ) : (
              <div className="grid gap-4 lg:grid-cols-3">
                {pack.stories.map((s) => (
                  <div
                    key={s.title}
                    className="flex flex-col gap-3 rounded-xl border border-separator bg-fill p-4"
                  >
                    <div>
                      <h3 className="font-semibold text-zinc-900 dark:text-white">{s.title}</h3>
                      {s.skills.length > 0 && (
                        <div className="mt-1.5 flex flex-wrap gap-1">
                          {s.skills.map((sk) => (
                            <span
                              key={sk}
                              className="rounded-md bg-zinc-200/70 px-1.5 py-0.5 text-[11px] font-medium text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300"
                            >
                              {sk}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                    <ul className="list-disc space-y-1.5 pl-4 text-xs leading-relaxed text-zinc-700 dark:text-zinc-300 flex-1">
                      {s.points.map((pt, i) => (
                        <li key={i}>{pt}</li>
                      ))}
                    </ul>
                    <p className="rounded-lg bg-indigo-500/5 p-2.5 text-xs leading-relaxed text-indigo-900 dark:bg-indigo-950/40 dark:text-indigo-200">
                      {s.hint}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </Card>

          {pack.hiring && (
            <Card
              title={`How ${pack.hiring.name} hires`}
              description="The rounds and what they look for, from the company's own pages."
              icon={<ListOrdered className="size-5" />}
            >
              <HiringGuideView guide={pack.hiring} />
            </Card>
          )}

          {/* Likely Questions + Questions to Ask */}
          <div className="grid gap-4 lg:grid-cols-[1.4fr_1fr]">
            <Card title="Likely questions & how to answer" icon={<MessageSquare className="size-5 text-zinc-500" />}>
              <ol className="flex flex-col divide-y divide-separator">
                {pack.questions.map((q, i) => (
                  <li key={i} className="py-3.5 first:pt-0 last:pb-0">
                    <p className="font-semibold text-sm text-zinc-900 dark:text-white">
                      {i + 1}. {q.question}
                    </p>
                    <p className="mt-1 text-xs leading-relaxed text-zinc-600 dark:text-zinc-400">{q.hint}</p>
                  </li>
                ))}
              </ol>
            </Card>

            <Card title="Questions to ask them" icon={<HelpCircle className="size-5 text-amber-500" />}>
              <ul className="flex flex-col gap-3 text-sm leading-relaxed text-zinc-700 dark:text-zinc-300">
                {pack.ask_them.map((q) => (
                  <li key={q} className="flex items-start gap-2 rounded-xl border border-separator bg-fill p-3">
                    <HelpCircle className="mt-0.5 size-4 shrink-0 text-zinc-400" />
                    <span>{q}</span>
                  </li>
                ))}
              </ul>
            </Card>

            {pack.coding_topics?.length > 0 && (
              <Card title="Coding round" description="If there's a coding test, these are your least-practised topics." icon={<Code2 className="size-5 text-teal-500" />}>
                <ul className="flex flex-col gap-3 text-sm">
                  {pack.coding_topics.map((t) => (
                    <li key={t.key}>
                      <span className="font-medium text-label">{t.label}</span>{" "}
                      <span className="text-xs text-label-2">({t.solved} solved)</span>
                      <div className="mt-1 flex flex-wrap gap-x-3 text-xs">
                        {t.links.map((l) => (
                          <a key={l.url} href={l.url} target="_blank" rel="noreferrer" className="text-tint hover:underline">{l.label}</a>
                        ))}
                      </div>
                    </li>
                  ))}
                </ul>
                <Link href="/practice" className="mt-3 inline-block text-xs font-medium text-tint hover:underline">Open Practice</Link>
              </Card>
            )}
          </div>
        </>
      )}
    </div>
  );
}

export default function PrepPage() {
  return (
    <Suspense>
      <PrepContent />
    </Suspense>
  );
}
