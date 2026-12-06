"use client";

import Link from "next/link";
import { useState } from "react";
import { AlertTriangle, ArrowRight, CheckCircle2, ExternalLink, FileText, Lightbulb, Sparkles, UploadCloud, X } from "lucide-react";

import { GlassButton, GlassTabs } from "@/components/liquid-glass";
import { EffortBadge } from "@/components/features/effort-badge";
import { Alert, Badge, Button, Input, ScoreGauge, Textarea, useAction } from "@/components/ui";
import { api } from "@/lib/api";
import { SOURCE_NAMES, formatPay, safeHref, timeAgo } from "@/lib/format";
import type { Job } from "@/lib/types";

type Eligibility = { status: "yes" | "no" | "unknown"; notes: string[] };
type TryMatch = { job: Job; score: number; strengths: string[]; gaps: string[]; eligibility: Eligibility };
type TryResult = {
  extraction: { contact: { full_name: string }; facts: { skills: string[] } } & Record<string, unknown>;
  roles: string[];
  graduation_year: number | null;
  matches: TryMatch[];
  scanned: number;
  filtered: number;
  tips: string[];
};

/** Where the browser keeps the profile read here until the visitor signs up (never on the server). */
export const TRY_PROFILE_KEY = "findintern:try-profile";
const KEEP_FOR_MS = 24 * 60 * 60 * 1000;

export function readTryProfile(): Record<string, unknown> | null {
  try {
    const saved = JSON.parse(localStorage.getItem(TRY_PROFILE_KEY) ?? "null");
    if (!saved || Date.now() - saved.at > KEEP_FOR_MS) {
      localStorage.removeItem(TRY_PROFILE_KEY);
      return null;
    }
    return saved.extraction;
  } catch {
    return null;
  }
}

function LinkedInHowTo() {
  return (
    <details className="text-xs text-zinc-500 dark:text-zinc-400">
      <summary className="cursor-pointer font-medium hover:text-zinc-900 dark:hover:text-zinc-200">
        How to export your LinkedIn profile as PDF
      </summary>
      <div className="mt-2 rounded-xl border border-separator bg-fill p-3 text-left">
        Open your LinkedIn profile → click <strong>Resources</strong> (or <strong>More</strong>) →{" "}
        <strong>Save to PDF</strong>, then drop that PDF above. FindIntern never logs in to LinkedIn.
      </div>
    </details>
  );
}

function MatchCard({ m }: { m: TryMatch }) {
  const { job } = m;
  const pay = formatPay(job);
  return (
    <li className="rounded-2xl border border-separator p-4">
      <div className="flex items-start gap-4">
        <ScoreGauge score={m.score} size={48} />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div className="min-w-0">
              <h3 className="font-semibold text-zinc-900 dark:text-white">{job.role}</h3>
              <p className="text-xs text-zinc-500 dark:text-zinc-400">
                {[job.company, job.workplace === "remote" ? "Remote" : job.location].filter(Boolean).join(" · ")}
              </p>
            </div>
            <span className="tabular-nums text-xs text-zinc-500">{timeAgo(job.posted_at ?? job.first_seen)}</span>
          </div>
          <div className="mt-2 flex flex-wrap gap-1.5 text-xs">
            <EffortBadge effort={job.effort} />
            {pay && <Badge tone={job.stipend_min === 0 ? "warning" : "success"}>{pay}</Badge>}
            {m.eligibility.status === "yes" && <Badge tone="success">You meet the criteria</Badge>}
          </div>
          <ul className="mt-3 space-y-1 text-sm">
            {m.strengths.map((s) => (
              <li key={s} className="flex gap-2 text-zinc-700 dark:text-zinc-300">
                <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-emerald-600" /> {s}
              </li>
            ))}
            {m.gaps.map((g) => (
              <li key={g} className="flex gap-2 text-zinc-600 dark:text-zinc-400">
                <AlertTriangle className="mt-0.5 size-4 shrink-0 text-amber-500" /> {g}
              </li>
            ))}
            {m.eligibility.status === "unknown" &&
              m.eligibility.notes.filter((n) => !n.startsWith("The listing doesn't say")).slice(0, 1).map((n) => (
                <li key={n} className="text-xs text-zinc-500">{n}</li>
              ))}
          </ul>
          <a href={safeHref(job.url)} target="_blank" rel="noreferrer" className="mt-3 inline-flex items-center gap-1 text-xs font-medium text-zinc-700 hover:text-zinc-900 dark:text-zinc-300">
            View on {SOURCE_NAMES[job.source] ?? job.source} <ExternalLink className="size-3" />
          </a>
        </div>
      </div>
    </li>
  );
}

const SAMPLE_PROFILE = `Asha Verma
Education: B.Tech Computer Science, 2022 - 2026 (CGPA 8.6)
Experience: Backend Intern, Acme Labs (May 2025 - Jul 2025)
- Built REST APIs with Python, FastAPI, and PostgreSQL serving 2k daily active users
- Added Redis caching and automated pytest checks in CI
Projects: Campus Connect - React, TypeScript, Node.js, PostgreSQL
Skills: Python, FastAPI, TypeScript, React, SQL, PostgreSQL, Redis, Docker, Git`;

export function TryIt() {
  const [mode, setMode] = useState<"pdf" | "text">("pdf");
  const [dragging, setDragging] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [text, setText] = useState("");
  const [usingSample, setUsingSample] = useState(false);
  const [linkedin, setLinkedin] = useState("");
  const [roles, setRoles] = useState("");
  const [city, setCity] = useState("");
  const [result, setResult] = useState<TryResult | null>(null);
  const run = useAction();

  function loadSample() {
    setMode("text");
    setText(SAMPLE_PROFILE);
    setRoles("Backend Intern, Software Engineer Intern");
    setCity("Bengaluru");
    setUsingSample(true);
    setResult(null);
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setResult(null);
    const form = new FormData();
    if (mode === "pdf" && file) form.append("file", file);
    else form.append("text", text);
    for (const [k, v] of Object.entries({ linkedin, roles, city })) if (v.trim()) form.append(k, v.trim());
    const res = await run.run(() => api<TryResult>("/public/try", { form }));
    if (res) {
      setResult(res);
      localStorage.setItem(TRY_PROFILE_KEY, JSON.stringify({ at: Date.now(), extraction: res.extraction }));
    }
  }

  const ready = mode === "pdf" ? Boolean(file) : Boolean(text.trim());

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <GlassTabs
          aria-label="Profile input method"
          value={mode}
          onValueChange={setMode}
          size="md"
          options={[
            { value: "pdf", label: "Resume / LinkedIn PDF" },
            { value: "text", label: "Paste profile text" },
          ]}
        />
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={loadSample}
            className="text-xs font-semibold text-tint hover:underline underline-offset-4"
          >
            Try with sample student profile
          </button>
          <span className="text-xs text-zinc-500 dark:text-zinc-400">
            Rules-only · No signup · Nothing saved on server
          </span>
        </div>
      </div>

      <form onSubmit={submit} className="flex flex-col gap-4">
        {mode === "pdf" ? (
          file ? (
            <div className="flex items-center justify-between gap-3 rounded-2xl border border-emerald-500/30 bg-emerald-500/5 px-4 py-4">
              <div className="flex min-w-0 items-center gap-3">
                <div className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-emerald-500/15 text-emerald-600 dark:text-emerald-400">
                  <FileText className="size-5" />
                </div>
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold text-zinc-900 dark:text-white">{file.name}</p>
                  <p className="text-xs text-zinc-500 dark:text-zinc-400">
                    {(file.size / 1024).toFixed(0)} KB · Ready to score
                  </p>
                </div>
              </div>
              <button
                type="button"
                aria-label="Remove file"
                onClick={() => setFile(null)}
                className="rounded-lg p-1.5 text-zinc-400 hover:bg-fill-strong hover:text-zinc-700 dark:hover:text-zinc-200"
              >
                <X className="size-4" />
              </button>
            </div>
          ) : (
            <label
              onDragOver={(e) => {
                e.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDragging(false);
                const dropped = e.dataTransfer.files?.[0];
                if (dropped) setFile(dropped);
              }}
              className={`flex cursor-pointer flex-col items-center gap-2.5 rounded-2xl border border-dashed px-6 py-9 text-center transition-all ${
                dragging
                  ? "border-emerald-500 bg-emerald-500/5"
                  : "border-separator bg-fill hover:border-zinc-400 hover:bg-fill dark:hover:border-white/25"
              }`}
            >
              <div className="flex size-11 items-center justify-center rounded-2xl border glass">
                <UploadCloud className="size-5 text-emerald-600 dark:text-emerald-400" />
              </div>
              <div>
                <span className="text-sm font-semibold text-zinc-900 dark:text-white">
                  Drop your resume or LinkedIn PDF here
                </span>
                <p className="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">
                  Or click to browse · PDF up to 5 MB and 10 pages
                </p>
              </div>
              <input
                type="file"
                accept="application/pdf"
                className="sr-only"
                onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              />
            </label>
          )
        ) : (
          <Textarea
            label="Your skills, projects, and education"
            rows={5}
            maxLength={30000}
            value={text}
            onChange={(e) => {
              setText(e.target.value);
              setUsingSample(false);
            }}
            placeholder="Paste your resume or LinkedIn About / Experience / Skills text…"
          />
        )}
        {usingSample && (
          <Alert tone="info">
            Sample CS student profile loaded—click <strong>Find matching internships</strong> to see live scoring, or replace it with your own resume before signing up.
          </Alert>
        )}

        <div className="grid gap-3.5 sm:grid-cols-3">
          <Input
            label="LinkedIn URL (optional)"
            value={linkedin}
            onChange={(e) => setLinkedin(e.target.value)}
            placeholder="linkedin.com/in/your-name"
          />
          <Input
            label="Target roles (optional)"
            value={roles}
            onChange={(e) => setRoles(e.target.value)}
            placeholder="Backend Intern, ML Intern"
          />
          <Input
            label="Preferred city (optional)"
            value={city}
            onChange={(e) => setCity(e.target.value)}
            placeholder="Bengaluru"
          />
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
          <GlassButton
            type="submit"
            material="tinted"
            size="lg"
            disabled={!ready || run.pending}
            icon={<Sparkles />}
            className="rounded-full bg-tint font-semibold text-white"
          >
            {run.pending ? "Scoring openings…" : "Find matching internships"}
          </GlassButton>
          <LinkedInHowTo />
        </div>
      </form>

      {run.error && <Alert tone="error">{run.error}</Alert>}

      {result && (
        <div className="flex flex-col gap-6" aria-live="polite">
          <div>
            <h2 className="text-xl font-semibold text-zinc-900 dark:text-white">
              {result.matches.length
                ? `${result.matches.length} internships that fit${result.extraction.contact.full_name ? `, ${result.extraction.contact.full_name.split(" ")[0]}` : ""}`
                : "No strong matches right now"}
            </h2>
            <p className="mt-1 text-sm text-zinc-500">
              Checked {result.scanned.toLocaleString()} open listings
              {result.roles.length > 0 && <> for {result.roles.slice(0, 3).join(", ")}</>}
              {result.filtered > 0 && <>; left out {result.filtered.toLocaleString()} that don&apos;t fit or you aren&apos;t eligible for</>}.
            </p>
            {result.extraction.facts.skills.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-1.5">
                {result.extraction.facts.skills.slice(0, 12).map((s) => <Badge key={s} tone="neutral">{s}</Badge>)}
              </div>
            )}
          </div>

          {result.tips.length > 0 && (
            <div className="rounded-2xl border border-amber-200/70 bg-amber-50/60 p-4 dark:border-amber-900/50 dark:bg-amber-950/20">
              <h3 className="flex items-center gap-2 text-sm font-semibold text-zinc-900 dark:text-white">
                <Lightbulb className="size-4 text-amber-500" /> Make your profile work harder
              </h3>
              <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-zinc-700 dark:text-zinc-300">
                {result.tips.map((t) => <li key={t}>{t}</li>)}
              </ul>
            </div>
          )}

          <ul className="flex flex-col gap-3">
            {result.matches.map((m) => <MatchCard key={m.job.id} m={m} />)}
          </ul>

          <div className="flex flex-wrap items-center gap-4 rounded-2xl border border-indigo-200/70 bg-indigo-50/60 p-5 dark:border-indigo-900/50 dark:bg-indigo-950/30">
            <p className="min-w-0 flex-1 text-sm text-zinc-700 dark:text-zinc-300">
              Sign up to keep this profile, get AI-checked matches, a tailored resume for each one, and an alert the
              moment a new one appears. What we read here comes with you.
            </p>
            <Link href="/signup" className="inline-flex items-center gap-2 rounded-full bg-tint px-3.5 py-2 text-sm font-medium text-white hover:bg-tint-hover pressable">
              Keep going <ArrowRight className="size-4" />
            </Link>
          </div>
        </div>
      )}
    </div>
  );
}

/** On onboarding: offer the profile read on the "Try it" page before signup. */
export function TryImport({ onImported }: { onImported: () => void }) {
  const [saved, setSaved] = useState(() => (typeof window === "undefined" ? null : readTryProfile()));
  const run = useAction();
  if (!saved) return null;

  async function use() {
    const res = await run.run(() => api("/resumes/import", { json: saved }));
    if (res) {
      localStorage.removeItem(TRY_PROFILE_KEY);
      setSaved(null);
      onImported();
    }
  }
  function discard() {
    localStorage.removeItem(TRY_PROFILE_KEY);
    setSaved(null);
  }

  return (
    <div className="flex flex-col gap-3 rounded-2xl border border-indigo-200/70 bg-indigo-50/60 p-5 dark:border-indigo-900/50 dark:bg-indigo-950/30">
      <p className="text-sm text-zinc-700 dark:text-zinc-300">
        You tried FindIntern before signing up. Use the profile we read then? You&apos;ll still check every fact
        before anything is used.
      </p>
      {run.error && <Alert tone="error">{run.error}</Alert>}
      <div className="flex gap-2">
        <Button size="sm" loading={run.pending} onClick={use}>Use that profile</Button>
        <Button size="sm" variant="ghost" onClick={discard}>No thanks</Button>
      </div>
    </div>
  );
}
