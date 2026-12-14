"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  Bookmark,
  Check,
  ExternalLink,
  GraduationCap,
  Minus,
  MoreHorizontal,
  RefreshCw,
  Send,
  Sparkles,
  ThumbsDown,
  Handshake,
} from "lucide-react";

import { GlassTabs } from "@/components/liquid-glass";
import { ApplicationPanel } from "@/components/features/application-panel";
import { rememberHandoff } from "@/components/features/apply-check";
import { ByoAiBanner } from "@/components/features/byo-ai-banner";
import { TailorPanel } from "@/components/features/tailor-panel";
import { TelegramNudge } from "@/components/features/telegram-nudge";
import {
  MatchFilterBar,
  NO_FILTERS,
  activeCount,
  filterQuery,
  type KindChoice,
  type MatchFilters,
} from "@/components/features/match-filters";
import { EffortBadge } from "@/components/features/effort-badge";
import { Alert, Badge, Button, Card, EmptyState, ScoreGauge, Skeleton, Toggle } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { APPLICATIONS_CHANGED, STATUS_LABEL, STATUS_TONE } from "@/lib/applications";
import { EXPERIENCED_FROM, FLAG_LABELS, SOURCE_NAMES, applySite, formatPay, jobKind, safeHref, timeAgo } from "@/lib/format";
import type { Application, ApplicationStatus, Match, MatchPage, MatchStatus, Message, Preferences } from "@/lib/types";

type Tab = "new" | "shortlisted" | "dismissed";

function MatchCard({ match, onChange }: { match: Match; onChange: () => void }) {
  const [open, setOpen] = useState(false);
  // Phones show the two main actions; the rest wait behind "More".
  const [more, setMore] = useState(false);
  const extra = more ? "" : "max-sm:hidden";
  const [application, setApplication] = useState<Application | null>(null);
  const [applyError, setApplyError] = useState<string | null>(null);
  const [applying, setApplying] = useState(false);

  const { job, reasons } = match;
  // Listings FindIntern can't submit itself are finished on the other site: the same tap opens
  // it, and the student is asked "Did you apply?" when they come back.
  const handoff = job.apply_kind !== "email" && job.apply_kind !== "ats_form";
  const site = applySite(job);
  const listingUrl = safeHref(job.apply_url || job.url);

  function openListing(applicationId: string, tab: Window | null = null) {
    rememberHandoff({ id: applicationId, role: job.role, company: job.company, site });
    if (!listingUrl) {
      tab?.close();
    } else if (tab) {
      tab.opener = null;
      tab.location.href = listingUrl;
    } else {
      window.open(listingUrl, "_blank", "noopener");
    }
  }

  const [letterCopied, setLetterCopied] = useState(false);

  async function apply() {
    setApplying(true);
    setApplyError(null);
    // A letter written ahead is copied in the tap itself (clipboard access needs the tap), so
    // the student only pastes it on the other site.
    if (handoff && match.cover_letter) {
      navigator.clipboard?.writeText(match.cover_letter).then(() => setLetterCopied(true), () => undefined);
    }
    // Opened inside the tap (browsers block pop-ups opened later), pointed at the listing once
    // the application is saved.
    const tab = handoff ? window.open("", "_blank") : null;
    try {
      const created = await api<Application>("/applications", { json: { match_id: match.id } });
      setApplication(created);
      window.dispatchEvent(new Event(APPLICATIONS_CHANGED));
      if (handoff) openListing(created.id, tab);
    } catch (err) {
      tab?.close();
      setApplyError(errorMessage(err));
    } finally {
      setApplying(false);
    }
  }

  const pay = formatPay(job);
  const warnings = [...(reasons.warnings ?? []).map((w) => FLAG_LABELS[w] ?? w)];

  const [feedback, setFeedback] = useState(match.feedback);
  async function rate(value: "useful" | "not_useful") {
    const next = feedback === value ? "" : value;
    setFeedback(next);
    try {
      await api<Message>(`/matches/${match.id}/feedback`, { method: "PUT", json: { feedback: next } });
    } catch {
      setFeedback(feedback);
    }
  }

  // Shortlist and "Not for me" change the card on the tap; the save runs behind it. The list
  // reloads a few seconds later, which leaves time for Undo. A failed save puts the card back.
  const [moved, setMoved] = useState<Match["decision"] | null>(null);
  const saving = useRef<Promise<unknown>>(Promise.resolve());
  const reload = useRef<ReturnType<typeof setTimeout> | null>(null);

  function save(decision: Match["decision"]) {
    if (reload.current) clearTimeout(reload.current);
    // Undo waits for the first save, so the two can't arrive out of order.
    const next = saving.current.then(() =>
      api<Message>(`/matches/${match.id}`, { method: "PATCH", json: { decision } }),
    );
    saving.current = next.catch(() => undefined);
    return next;
  }

  function decide(decision: Match["decision"]) {
    setApplyError(null);
    setMoved(decision);
    save(decision).then(
      () => {
        reload.current = setTimeout(onChange, 5_000);
      },
      (err) => {
        setMoved(null);
        setApplyError(`That didn't save, so nothing changed. ${errorMessage(err)}`);
      },
    );
  }

  function undo() {
    setMoved(null);
    save(match.decision).catch((err) => setApplyError(`Undo didn't save. ${errorMessage(err)}`));
  }

  if (moved) {
    const text =
      moved === "shortlisted"
        ? "Saved to your shortlist."
        : moved === "dismissed"
          ? "Hidden. You won't see this one again."
          : "Back in New.";
    return (
      <li className="flex items-center justify-between gap-3 rounded-2xl border glass px-5 py-3 text-sm">
        <span className="flex min-w-0 flex-col">
          <span className="font-medium text-zinc-700 dark:text-zinc-200">{text}</span>
          <span className="truncate text-xs text-zinc-500 dark:text-zinc-400">{job.role} · {job.company}</span>
        </span>
        <Button size="sm" variant="ghost" onClick={undo}>
          Undo
        </Button>
      </li>
    );
  }

  return (
    <li className="rounded-2xl border glass p-5 glass-interactive">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start">
        {/* Match Radial Score */}
        <div className="flex items-center gap-3 sm:flex-col sm:items-center">
          <ScoreGauge score={match.score} size={54} />
          <span className="text-[11px] tabular-nums text-zinc-500 dark:text-zinc-400 sm:text-center">
            {match.method === "keyword" ? "Keyword" : "AI Fit"}
          </span>
        </div>

        {/* Content */}
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <h3 className="text-base font-semibold text-zinc-900 dark:text-white leading-snug">
                {job.role}
              </h3>
              <p className="text-xs font-medium text-zinc-500 dark:text-zinc-400 mt-0.5">
                {[job.company, job.workplace === "remote" ? "Remote" : job.location].filter(Boolean).join(" · ")}
              </p>
            </div>
            <span className="text-xs text-zinc-500 dark:text-zinc-400">
              {timeAgo(job.posted_at ?? job.first_seen)} · {SOURCE_NAMES[job.source] ?? job.source}
            </span>
          </div>

          {/* Badges */}
          <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
            <EffortBadge effort={job.effort} />
            {job.job_type !== "internship" && <Badge tone="brand">{jobKind(job)}</Badge>}
            {pay && <Badge tone={job.stipend_min === 0 ? "warning" : "success"}>{pay}</Badge>}
            {job.duration_months && <Badge tone="neutral">{job.duration_months} mo</Badge>}
            {match.application_status && (
              <Link href="/applications">
                <Badge tone={STATUS_TONE[match.application_status as ApplicationStatus]}>
                  {STATUS_LABEL[match.application_status as ApplicationStatus]}
                </Badge>
              </Link>
            )}
            {handoff && match.cover_letter && !match.application_status && (
              <Badge tone="brand">Cover letter ready</Badge>
            )}
            {match.resume_label && (
              <Badge tone="neutral">Best resume: {match.resume_label}</Badge>
            )}
            {warnings.map((w) => (
              <Badge key={w} tone="error">
                <AlertTriangle className="size-3 mr-1 inline" /> {w}
              </Badge>
            ))}
          </div>

          {reasons.eligibility && reasons.eligibility.status !== "no" && (
            <p className="mt-2.5 text-xs text-zinc-500 dark:text-zinc-400">
              {reasons.eligibility.status === "yes" ? (
                <span className="font-medium text-emerald-700 dark:text-emerald-400">
                  You fit what it asks: {reasons.eligibility.notes.join("; ")}
                </span>
              ) : (
                <span>Eligibility: {reasons.eligibility.notes.join("; ")}</span>
              )}
            </p>
          )}

          {/* Reasons & Strengths / Gaps */}
          {reasons.summary && (
            <p className="mt-3 text-sm leading-relaxed text-zinc-600 dark:text-zinc-400">
              {reasons.summary}
            </p>
          )}

          <div className="mt-2.5 grid gap-2 text-sm sm:grid-cols-2">
            {reasons.strengths && reasons.strengths.length > 0 && (
              <ul className="space-y-1">
                {reasons.strengths.map((s) => (
                  <li key={s} className="flex items-start gap-1.5 text-emerald-700 dark:text-emerald-400">
                    <Check className="size-3.5 shrink-0 mt-0.5" />
                    <span>{s}</span>
                  </li>
                ))}
              </ul>
            )}
            {reasons.gaps && reasons.gaps.length > 0 && (
              <ul className="space-y-1">
                {reasons.gaps.map((g) => (
                  <li key={g} className="flex items-start gap-1.5 text-zinc-500 dark:text-zinc-400">
                    <Minus className="size-3.5 shrink-0 mt-0.5" />
                    <span>{g}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>

          {/* Action Row */}
          <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-separator pt-3">
            {!match.application_status && !application && (
              <Button
                size="sm"
                loading={applying}
                onClick={apply}
                icon={handoff ? <ExternalLink className="size-3.5" /> : <Send className="size-3.5" />}
              >
                {handoff ? `Apply on ${site}` : "Apply"}
              </Button>
            )}
            {handoff && match.application_status === "needs_action" && match.application_id && !application && (
              <Button
                size="sm"
                onClick={() => openListing(match.application_id!)}
                icon={<ExternalLink className="size-3.5" />}
              >
                Finish on {site}
              </Button>
            )}
            <Button size="sm" variant="secondary" className={extra} onClick={() => setOpen(!open)} icon={<Sparkles className="size-3.5" />}>
              {open ? "Hide resume" : match.has_tailored ? "View tailored resume" : "Tailor resume"}
            </Button>
            {match.decision !== "shortlisted" && (
              <Button size="sm" variant="outline" onClick={() => decide("shortlisted")} icon={<Bookmark className="size-3.5" />}>
                Shortlist
              </Button>
            )}
            {match.decision !== "dismissed" && (
              <Button size="sm" variant="ghost" className={extra} onClick={() => decide("dismissed")} icon={<ThumbsDown className="size-3.5" />}>
                Not for me
              </Button>
            )}
            {match.decision !== "new" && (
              <Button size="sm" variant="ghost" onClick={() => decide("new")}>
                Restore
              </Button>
            )}
            <Link
              href={`/referrals/new?job=${job.id}`}
              className={`${extra} inline-flex items-center gap-1 px-2 text-xs font-medium text-zinc-500 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-200`}
            >
              <Handshake className="size-3.5" /> Ask for a referral
            </Link>
            {match.has_guide && (
              <Link
                href={`/prep?job=${job.id}`}
                className={`${extra} inline-flex items-center gap-1 px-2 text-xs font-medium text-zinc-500 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-200`}
              >
                <GraduationCap className="size-3.5" /> How they hire
              </Link>
            )}
            <Button size="sm" variant="ghost" className="sm:hidden" aria-expanded={more} onClick={() => setMore(!more)} icon={<MoreHorizontal className="size-3.5" />}>
              {more ? "Less" : "More"}
            </Button>
            <a
              href={safeHref(job.url)}
              target="_blank"
              rel="noreferrer"
              className="ml-auto inline-flex items-center gap-1 text-xs text-zinc-500 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-200"
            >
              <span>View listing</span>
              <ExternalLink className="size-3" />
            </a>
          </div>

          <div className="mt-3 flex items-center gap-2 text-xs text-zinc-500 dark:text-zinc-400">
            <span>Is this a good match for you?</span>
            {(["useful", "not_useful"] as const).map((value) => (
              <button
                key={value}
                type="button"
                aria-pressed={feedback === value}
                onClick={() => void rate(value)}
                className={`rounded-lg border px-2 py-0.5 font-medium transition ${
                  feedback === value
                    ? "border-transparent bg-tint text-white "
                    : "border-separator hover:border-zinc-400"
                }`}
              >
                {value === "useful" ? "Yes" : "No"}
              </button>
            ))}
          </div>

          {applyError && (
            <div className="mt-3">
              {/facts/i.test(applyError) ? (
                <Alert tone="warning">
                  One last step before your first application:{" "}
                  <Link href="/profile" className="font-semibold underline">check your details</Link>, then come back and apply.
                </Alert>
              ) : (
                <Alert tone="error">{applyError}</Alert>
              )}
            </div>
          )}
          {letterCopied && (
            <div className="mt-3">
              <Alert tone="success">
                Cover letter copied. On {site}, paste it where it asks why you should be hired.
              </Alert>
            </div>
          )}
          {application && (
            <div className="mt-4 border-t border-separator pt-4">
              <ApplicationPanel application={application} onChange={setApplication} />
            </div>
          )}
          {open && (
            <div className="mt-4">
              <TailorPanel match={match} onTailored={onChange} />
            </div>
          )}
        </div>
      </div>
    </li>
  );
}

function MatchesContent() {
  const searchParams = useSearchParams();
  const focusId = searchParams.get("id");
  const [focused, setFocused] = useState<Match | null>(null);
  const [tab, setTab] = useState<Tab>("new");
  const [showLow, setShowLow] = useState(false);
  const [filters, setFilters] = useState<MatchFilters>(NO_FILTERS);
  // Narrowing to one kind of job: for people who want both, or have experience.
  const [kinds, setKinds] = useState<KindChoice>("");
  useEffect(() => {
    api<Preferences>("/preferences")
      .then((p) =>
        setKinds((p.experience_years ?? 0) >= EXPERIENCED_FROM ? "experienced" : p.job_types.length > 1 ? "both" : ""),
      )
      .catch(() => undefined);
  }, []);
  const [page, setPage] = useState(1);
  const [data, setData] = useState<MatchPage | null>(null);
  const [status, setStatus] = useState<MatchStatus | null>(null);
  const [notice, setNotice] = useState<{ tone: "success" | "error"; text: string } | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  // Set while a matching run started from here (or from onboarding) is still going.
  const [waitingSince, setWaitingSince] = useState<number | null>(() =>
    searchParams.get("finding") === "1" ? Date.now() : null,
  );

  const load = useCallback(async () => {
    try {
      const query: Record<string, string | string[]> = { decision: tab, page: String(page), ...filterQuery(filters) };
      if (showLow && !filters.minScore) query.min_score = "0";
      const [d, s, f] = await Promise.all([
        api<MatchPage>("/matches", { query }),
        api<MatchStatus>("/matches/status"),
        focusId ? api<Match>(`/matches/${encodeURIComponent(focusId)}`).catch(() => null) : Promise.resolve(null),
      ]);
      setData(d);
      setStatus(s);
      setFocused(f);
    } catch (err) {
      setNotice({ tone: "error", text: errorMessage(err) });
    }
  }, [tab, page, showLow, filters, focusId]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load();
  }, [load]);

  // Poll until the run that started after `waitingSince` has finished, for up to two minutes.
  useEffect(() => {
    if (waitingSince === null) return;
    const finished = status?.last_run?.finished_at;
    const started = status?.last_run ? Date.parse(status.last_run.started_at) : 0;
    if ((finished && started >= waitingSince - 15_000) || Date.now() - waitingSince > 120_000) {
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setWaitingSince(null);
      return;
    }
    const timer = setTimeout(() => void load(), 4_000);
    return () => clearTimeout(timer);
  }, [waitingSince, status, load]);

  async function refresh() {
    setRefreshing(true);
    try {
      await api<Message>("/matches/refresh", { method: "POST" });
      setWaitingSince(Date.now());
    } catch (err) {
      setNotice({ tone: "error", text: errorMessage(err) });
    } finally {
      setRefreshing(false);
    }
  }

  const run = status?.last_run;
  const pages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;
  const filtered = activeCount(filters) > 0;
  const hidden = data && status && !filtered && !filters.minScore ? Math.max(0, (status.counts.new ?? 0) - data.total) : 0;

  return (
    <div className="flex flex-col gap-4 sm:gap-6">
      {/* Header: kept short on phones so the first match shows without scrolling. */}
      <div className="flex items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-zinc-900 dark:text-white">
            Matches
          </h1>
          <p className="mt-1 text-sm text-zinc-500 dark:text-zinc-400 max-sm:hidden">
            Open jobs that fit your preferences, best first.
          </p>
        </div>
        <Button
          variant="secondary"
          size="sm"
          loading={refreshing || waitingSince !== null}
          onClick={refresh}
          aria-label="Refresh matches"
          icon={<RefreshCw className="size-3.5" />}
        >
          <span className="max-sm:sr-only">
            {refreshing || waitingSince !== null ? "Finding matches…" : "Refresh matches"}
          </span>
        </Button>
      </div>

      {notice && <Alert tone={notice.tone}>{notice.text}</Alert>}

      {focused && (
        <div className="flex flex-col gap-2 rounded-2xl border border-indigo-200/80 bg-indigo-50/40 p-4 dark:border-indigo-900/50 dark:bg-indigo-950/20">
          <div className="flex items-center justify-between gap-2 text-xs">
            <Badge tone="brand">Selected match</Badge>
            <Link href="/matches" className="font-medium text-indigo-600 hover:underline dark:text-indigo-400">
              Clear highlight
            </Link>
          </div>
          <ul className="flex flex-col">
            <MatchCard match={focused} onChange={load} />
          </ul>
        </div>
      )}

      {/* Phones skip this: Internshala-style listings open without it, and an email or form
          application asks for it at the tap. */}
      {status && !status.facts_confirmed && (
        <div className="max-sm:hidden">
          <Alert tone="warning">
            Before FindIntern sends an application for you, <Link href="/profile" className="underline font-semibold">check your details</Link> once.
          </Alert>
        </div>
      )}

      {status?.shared_ai_exhausted ||
      (!status?.using_own_key && status?.last_run?.error && /quota/i.test(status.last_run.error)) ? (
        <ByoAiBanner />
      ) : (
        status?.last_run?.error && <Alert tone="warning">{status.last_run.error}</Alert>
      )}

      {/* Phones get straight to the matches; these details show on wider screens. */}
      {status && !status.llm_available && (
        <div className="max-sm:hidden">
        <Alert tone="info">
          Scores are quick keyword matches. <Link href="/settings" className="underline font-semibold">Add an AI key</Link> for smarter scores with reasons and reworded resumes.
        </Alert>
        </div>
      )}

      {/* Scored Run Summary */}
      {run && (
        <Card className="max-sm:hidden">
          <div className="flex flex-col gap-2 text-sm leading-relaxed text-zinc-600 dark:text-zinc-300">
            <p>
              Checked <strong>{run.considered.toLocaleString("en-IN")}</strong> open jobs {timeAgo(run.started_at)}:{" "}
              <strong className="text-emerald-600 dark:text-emerald-400">{run.passed}</strong> fit your filters
              {run.llm_scored ? `, ${run.llm_scored} scored by AI` : ""}.
            </p>
            {run.error && <p className="text-amber-600 dark:text-amber-400">{run.error}</p>}
            {Object.keys(run.filtered).length > 0 && (
              <details className="mt-1">
                <summary className="cursor-pointer text-zinc-500 dark:text-zinc-400 hover:text-zinc-800 dark:hover:text-zinc-200">
                  Why were the others left out?
                </summary>
                <ul className="mt-2 grid gap-1.5 sm:grid-cols-2 rounded-xl bg-fill p-3">
                  {Object.entries(run.filtered)
                    .sort((a, b) => b[1] - a[1])
                    .map(([k, n]) => (
                      <li key={k} className="text-zinc-600 dark:text-zinc-400">
                        {status?.reasons[k] ?? k}: <strong>{n.toLocaleString("en-IN")}</strong>
                      </li>
                    ))}
                </ul>
                <p className="mt-2 text-[11px] text-zinc-500 dark:text-zinc-400">
                  Change these in <Link href="/preferences" className="underline">Preferences</Link>.
                </p>
              </details>
            )}
          </div>
        </Card>
      )}

      {/* Tabs & Controls */}
      <div className="flex flex-wrap items-center gap-3 border-b border-separator pb-3">
        <GlassTabs
          aria-label="Match decision tabs"
          value={tab}
          onValueChange={(t) => {
            setTab(t);
            setPage(1);
          }}
          options={(["new", "shortlisted", "dismissed"] as Tab[]).map((t) => ({
            value: t,
            label: (
              <span className="inline-flex items-center gap-1.5">
                <span>{{ new: "New", shortlisted: "Shortlisted", dismissed: "Dismissed" }[t]}</span>
                {status?.counts[t] ? (
                  <span className="rounded-full bg-black/10 px-1.5 py-0.5 tabular-nums text-[10px] dark:bg-white/15">
                    {/* The list hides weaker matches: count what it shows. */}
                    {t === "new" && tab === "new" && data && !showLow ? data.total : status.counts[t]}
                  </span>
                ) : null}
              </span>
            ),
          }))}
        />
        {tab === "new" && (
          <div className="ml-auto">
            <Toggle
              label="Weaker matches"
              checked={showLow}
              onChange={(v) => {
                setShowLow(v);
                setPage(1);
              }}
            />
          </div>
        )}
      </div>

      <MatchFilterBar
        kinds={kinds}
        value={filters}
        onChange={(f) => {
          setFilters(f);
          setPage(1);
        }}
      />

      {data && filtered && (
        <p className="-mt-2 pl-1 text-[13px] text-label-2">
          {data.total.toLocaleString("en-IN")} {data.total === 1 ? "match" : "matches"} fit these filters
        </p>
      )}

      {!data ? (
        <div className="flex flex-col gap-3">
          {[1, 2, 3].map((i) => (
            <div key={i} className="flex gap-4 rounded-2xl border glass p-5">
              <Skeleton className="size-14 rounded-full shrink-0" />
              <div className="flex flex-1 flex-col gap-2.5">
                <Skeleton className="h-5 w-1/3" />
                <Skeleton className="h-4 w-1/4" />
                <div className="flex gap-2">
                  <Skeleton className="h-5 w-16 rounded-full" />
                  <Skeleton className="h-5 w-20 rounded-full" />
                </div>
              </div>
            </div>
          ))}
        </div>
      ) : data.total === 0 && filtered ? (
        <EmptyState
          icon={<Sparkles className="size-6" />}
          title="No matches fit these filters"
          description="Try a lower score or pay, another work mode, or clear the filters."
          action={
            <Button size="sm" variant="secondary" onClick={() => { setFilters({ ...NO_FILTERS, sort: filters.sort }); setPage(1); }}>
              Clear filters
            </Button>
          }
        />
      ) : data.total === 0 && waitingSince !== null && tab === "new" ? (
        <div className="flex flex-col items-center gap-3 rounded-3xl border border-separator bg-fill px-6 py-14 text-center" role="status">
          <RefreshCw className="size-6 animate-spin text-tint" />
          <p className="text-lg font-semibold text-label">Finding your matches…</p>
          <p className="max-w-sm text-sm text-label-2">
            Checking every open listing against your resume. This usually takes under a minute; you can stay on this page.
          </p>
        </div>
      ) : data.total === 0 ? (
        <EmptyState
          icon={tab === "shortlisted" ? <Bookmark className="size-6" /> : <Sparkles className="size-6" />}
          title={tab === "new" ? "No strong matches found yet" : tab === "shortlisted" ? "No shortlisted jobs" : "No dismissed jobs"}
          description={
            tab === "new"
              ? run
                ? "None of the latest listings met your current match criteria. Turn on “Weaker matches” or widen your preferences."
                : "Configure your target roles and preferences, then trigger a match refresh to evaluate jobs."
              : tab === "shortlisted"
                ? "Jobs you bookmark for later will appear here."
                : "Jobs you've marked as “Not for me” will appear here."
          }
          action={
            tab === "new" ? (
              <div className="flex items-center gap-3">
                <Link href="/preferences">
                  <Button size="sm" variant="secondary">Adjust preferences</Button>
                </Link>
                <Button size="sm" onClick={refresh} loading={refreshing} icon={<RefreshCw className="size-3.5" />}>
                  Refresh matches
                </Button>
              </div>
            ) : undefined
          }
        />
      ) : (
        <>
        {tab === "new" && page === 1 && <TelegramNudge />}
        <ul className="flex flex-col gap-3">
          {data.items.map((m) => (
            <MatchCard key={m.id} match={m} onChange={load} />
          ))}
        </ul>
        </>
      )}

      {data && tab === "new" && !showLow && hidden > 0 && page >= pages && (
        <div className="flex flex-col items-start gap-3 rounded-3xl border border-dashed border-separator p-5 sm:flex-row sm:items-center animate-rise">
          <div className="flex-1">
            <p className="text-sm font-semibold text-label">
              {hidden.toLocaleString("en-IN")} more {hidden === 1 ? "job passed" : "jobs passed"} your filters but scored below the bar
            </p>
            <p className="mt-0.5 text-[13px] text-label-2">
              {status?.llm_available
                ? "They are still open and fit your preferences. Worth a quick look."
                : "Keyword scoring is strict, so good roles often land here. Worth a quick look."}
            </p>
          </div>
          <Button size="sm" onClick={() => { setShowLow(true); setPage(1); }} icon={<Sparkles className="size-3.5" />}>
            Show all {(hidden + data.total).toLocaleString("en-IN")}
          </Button>
        </div>
      )}

      {/* Pagination */}
      {data && pages > 1 && (
        <div className="flex items-center justify-center gap-3 pt-4">
          <Button
            size="sm"
            variant="secondary"
            disabled={page <= 1}
            onClick={() => setPage(page - 1)}
          >
            Previous
          </Button>
          <span className="text-xs tabular-nums text-zinc-500 dark:text-zinc-400">
            Page {page} of {pages}
          </span>
          <Button
            size="sm"
            variant="secondary"
            disabled={page >= pages}
            onClick={() => setPage(page + 1)}
          >
            Next
          </Button>
        </div>
      )}
    </div>
  );
}

export default function MatchesPage() {
  return (
    <Suspense>
      <MatchesContent />
    </Suspense>
  );
}
