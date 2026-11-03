"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { ApplicationPanel } from "@/components/features/application-panel";
import { TailorPanel } from "@/components/features/tailor-panel";
import { Alert, Badge, Button, Card, Toggle } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { STATUS_LABEL, STATUS_TONE } from "@/lib/applications";
import { FLAG_LABELS, SOURCE_NAMES, formatPay, timeAgo } from "@/lib/format";
import type { Application, ApplicationStatus, Match, MatchPage, MatchStatus, Message } from "@/lib/types";

type Tab = "new" | "shortlisted" | "dismissed";

function ScoreRing({ score }: { score: number }) {
  const tone = score >= 80 ? "bg-green-600" : score >= 65 ? "bg-lime-600" : score >= 40 ? "bg-amber-500" : "bg-zinc-400";
  return (
    <div className={`flex size-12 shrink-0 items-center justify-center rounded-full text-sm font-semibold text-white ${tone}`} title="Match score">
      {score}
    </div>
  );
}

function MatchCard({ match, onChange }: { match: Match; onChange: () => void }) {
  const [open, setOpen] = useState(false);
  const [application, setApplication] = useState<Application | null>(null);
  const [applyError, setApplyError] = useState<string | null>(null);
  const [applying, setApplying] = useState(false);

  async function apply() {
    setApplying(true);
    setApplyError(null);
    try {
      setApplication(await api<Application>("/applications", { json: { match_id: match.id } }));
    } catch (err) {
      setApplyError(errorMessage(err));
    } finally {
      setApplying(false);
    }
  }
  const { job, reasons } = match;
  const pay = formatPay(job);
  const warnings = [
    ...(reasons.warnings ?? []).map((w) => FLAG_LABELS[w] ?? w),
  ];

  async function decide(decision: Match["decision"]) {
    await api<Message>(`/matches/${match.id}`, { method: "PATCH", json: { decision } });
    onChange();
  }

  return (
    <li className="rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
      <div className="flex gap-4">
        <ScoreRing score={match.score} />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <h3 className="font-semibold">{job.role}</h3>
              <p className="text-sm text-zinc-600 dark:text-zinc-400">{job.company} · {job.workplace === "remote" ? "Remote" : job.location}</p>
            </div>
            <span className="text-xs text-zinc-500">{timeAgo(job.posted_at ?? job.first_seen)} · {SOURCE_NAMES[job.source] ?? job.source}</span>
          </div>
          <div className="mt-2 flex flex-wrap gap-2">
            {pay && <Badge tone="success">{pay}</Badge>}
            {job.duration_months && <Badge>{job.duration_months} months</Badge>}
            {match.application_status && (
              <Link href="/applications"><Badge tone={STATUS_TONE[match.application_status as ApplicationStatus]}>{STATUS_LABEL[match.application_status as ApplicationStatus]}</Badge></Link>
            )}
            {match.resume_label && <Badge>Best resume: {match.resume_label}</Badge>}
            {match.method === "keyword" && <Badge>Quick score</Badge>}
            {warnings.map((w) => <Badge key={w} tone="error">⚠ {w}</Badge>)}
          </div>
          {reasons.summary && <p className="mt-3 text-sm">{reasons.summary}</p>}
          <div className="mt-2 grid gap-1 text-sm sm:grid-cols-2">
            <ul>{(reasons.strengths ?? []).map((s) => <li key={s} className="text-green-700 dark:text-green-400">✓ {s}</li>)}</ul>
            <ul>{(reasons.gaps ?? []).map((g) => <li key={g} className="text-zinc-500">– {g}</li>)}</ul>
          </div>
          <div className="mt-4 flex flex-wrap items-center gap-2">
            {!match.application_status && !application && (
              <Button loading={applying} onClick={apply}>{applying ? "Preparing…" : "Apply"}</Button>
            )}
            <Button variant="secondary" onClick={() => setOpen(!open)}>
              {open ? "Close" : match.has_tailored ? "View tailored resume" : "Tailor resume"}
            </Button>
            {match.decision !== "shortlisted" && <Button variant="secondary" onClick={() => decide("shortlisted")}>Shortlist</Button>}
            {match.decision !== "dismissed" && <Button variant="ghost" onClick={() => decide("dismissed")}>Not for me</Button>}
            {match.decision !== "new" && <Button variant="ghost" onClick={() => decide("new")}>Move back</Button>}
            <a href={job.url} target="_blank" rel="noreferrer" className="ml-auto text-sm underline">View listing</a>
          </div>
          {applyError && <div className="mt-3"><Alert tone="error">{applyError}</Alert></div>}
          {application && <div className="mt-4"><ApplicationPanel application={application} onChange={setApplication} /></div>}
          {open && <div className="mt-4"><TailorPanel match={match} onTailored={onChange} /></div>}
        </div>
      </div>
    </li>
  );
}

export default function MatchesPage() {
  const [tab, setTab] = useState<Tab>("new");
  const [showLow, setShowLow] = useState(false);
  const [page, setPage] = useState(1);
  const [data, setData] = useState<MatchPage | null>(null);
  const [status, setStatus] = useState<MatchStatus | null>(null);
  const [notice, setNotice] = useState<{ tone: "success" | "error"; text: string } | null>(null);

  const load = useCallback(async () => {
    try {
      const query: Record<string, string> = { decision: tab, page: String(page) };
      if (showLow) query.min_score = "0";
      const [d, s] = await Promise.all([api<MatchPage>("/matches", { query }), api<MatchStatus>("/matches/status")]);
      setData(d);
      setStatus(s);
    } catch (err) {
      setNotice({ tone: "error", text: errorMessage(err) });
    }
  }, [tab, page, showLow]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load();
  }, [load]);

  async function refresh() {
    try {
      const res = await api<Message>("/matches/refresh", { method: "POST" });
      setNotice({ tone: "success", text: res.message });
      setTimeout(() => void load(), 15_000);
    } catch (err) {
      setNotice({ tone: "error", text: errorMessage(err) });
    }
  }

  const run = status?.last_run;
  const pages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">Matches</h1>
          <p className="mt-1 text-sm text-zinc-500">Jobs that fit your preferences, best first.</p>
        </div>
        <Button variant="secondary" onClick={refresh}>Refresh matches</Button>
      </div>
      {notice && <Alert tone={notice.tone}>{notice.text}</Alert>}
      {status && !status.facts_confirmed && (
        <Alert tone="warning">Confirm your facts on the <Link href="/profile" className="underline">Profile</Link> page to tailor resumes.</Alert>
      )}
      {status && !status.llm_available && (
        <Alert tone="info">
          Scores are quick keyword matches. <Link href="/settings" className="underline">Add an AI key</Link> for smarter scores with reasons and tailored rewriting.
        </Alert>
      )}
      {run && (
        <Card>
          <div className="flex flex-col gap-2 text-sm">
            <p>
              Checked <strong>{run.considered.toLocaleString("en-IN")}</strong> open jobs {timeAgo(run.started_at)}:{" "}
              <strong>{run.passed}</strong> fit your filters{run.llm_scored ? `, ${run.llm_scored} scored by AI` : ""}.
            </p>
            {run.error && <p className="text-amber-700 dark:text-amber-400">{run.error}</p>}
            {Object.keys(run.filtered).length > 0 && (
              <details>
                <summary className="cursor-pointer text-zinc-500">Why were the others left out?</summary>
                <ul className="mt-2 grid gap-1 sm:grid-cols-2">
                  {Object.entries(run.filtered).sort((a, b) => b[1] - a[1]).map(([k, n]) => (
                    <li key={k} className="text-zinc-600 dark:text-zinc-400">{status?.reasons[k] ?? k}: {n.toLocaleString("en-IN")}</li>
                  ))}
                </ul>
                <p className="mt-2 text-xs text-zinc-500">Change these in <Link href="/preferences" className="underline">Preferences</Link>.</p>
              </details>
            )}
          </div>
        </Card>
      )}

      <div className="flex flex-wrap items-center gap-2">
        {(["new", "shortlisted", "dismissed"] as Tab[]).map((t) => (
          <button
            key={t}
            onClick={() => { setTab(t); setPage(1); }}
            className={`rounded-full px-3 py-1 text-sm ${tab === t ? "bg-zinc-900 text-white dark:bg-white dark:text-zinc-900" : "bg-zinc-100 dark:bg-zinc-800"}`}
          >
            {{ new: "New", shortlisted: "Shortlisted", dismissed: "Dismissed" }[t]}
            {status?.counts[t] ? ` (${status.counts[t]})` : ""}
          </button>
        ))}
        {tab === "new" && <div className="ml-auto"><Toggle label="Show weaker matches" checked={showLow} onChange={(v) => { setShowLow(v); setPage(1); }} /></div>}
      </div>

      {data?.total === 0 && (
        <Alert tone="info">
          {tab === "new"
            ? run
              ? "No strong matches right now. Try “Show weaker matches”, widen your preferences, or check back after the next job refresh."
              : "Set your preferences and press “Refresh matches”."
            : "Nothing here yet."}
        </Alert>
      )}
      <ul className="flex flex-col gap-3">{data?.items.map((m) => <MatchCard key={m.id} match={m} onChange={load} />)}</ul>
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
