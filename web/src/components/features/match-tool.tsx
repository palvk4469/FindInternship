"use client";

import { useState } from "react";

import { Alert, Badge, Button, ScoreGauge, Textarea, useAction } from "@/components/ui";
import { api } from "@/lib/api";

type Report = {
  job_terms: string[];
  matched: string[];
  missing: string[];
  coverage: number | null;
  resume_notes: string[];
  advice: string[];
};

export function MatchTool() {
  const [job, setJob] = useState("");
  const [resume, setResume] = useState("");
  const [report, setReport] = useState<Report | null>(null);
  const run = useAction();

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setReport(null);
    const res = await run.run(() => api<Report>("/tools/match", { json: { job, resume } }));
    if (res) setReport(res);
  }

  return (
    <div className="flex flex-col gap-6">
      <form onSubmit={submit} className="flex flex-col gap-4">
        <Textarea
          label="The job description"
          rows={7}
          required
          maxLength={24000}
          value={job}
          onChange={(e) => setJob(e.target.value)}
          placeholder="Paste the whole listing, including the skills it asks for."
        />
        <Textarea
          label="Your resume, as text"
          rows={9}
          required
          maxLength={24000}
          value={resume}
          onChange={(e) => setResume(e.target.value)}
          placeholder="Open your resume PDF, select all, copy, and paste it here."
          hint="We don't keep what you paste. Leave out anything you don't want to share."
        />
        <div><Button type="submit" loading={run.pending}>Compare</Button></div>
      </form>

      {run.error && <Alert tone="error">{run.error}</Alert>}

      {report && (
        <div className="flex flex-col gap-6" aria-live="polite">
          {report.coverage !== null && (
            <div className="flex items-center gap-4">
              <ScoreGauge score={report.coverage} size={64} />
              <p className="leading-relaxed text-zinc-700 dark:text-zinc-300">
                Your resume shows <strong>{report.matched.length}</strong> of the{" "}
                <strong>{report.job_terms.length}</strong> technologies this listing mentions.
              </p>
            </div>
          )}

          {report.matched.length > 0 && (
            <div>
              <h2 className="text-sm font-semibold text-zinc-900 dark:text-white">Your resume shows</h2>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {report.matched.map((t) => <Badge key={t} tone="success">{t}</Badge>)}
              </div>
            </div>
          )}
          {report.missing.length > 0 && (
            <div>
              <h2 className="text-sm font-semibold text-zinc-900 dark:text-white">The listing mentions, your resume doesn&apos;t</h2>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {report.missing.map((t) => <Badge key={t} tone="warning">{t}</Badge>)}
              </div>
            </div>
          )}

          {report.advice.length > 0 && (
            <ul className="list-disc space-y-2 pl-5 text-sm leading-relaxed text-zinc-700 dark:text-zinc-300">
              {report.advice.map((a) => <li key={a}>{a}</li>)}
            </ul>
          )}

          {report.resume_notes.length > 0 && (
            <div>
              <h2 className="text-sm font-semibold text-zinc-900 dark:text-white">About the resume itself</h2>
              <ul className="mt-2 list-disc space-y-2 pl-5 text-sm leading-relaxed text-zinc-700 dark:text-zinc-300">
                {report.resume_notes.map((n) => <li key={n}>{n}</li>)}
              </ul>
            </div>
          )}
        </div>
      )}

      <p className="text-xs leading-relaxed text-zinc-500 dark:text-zinc-400">
        This only recognises common technologies, so it can miss what a listing really asks for. It is a prompt
        to check your resume, not a score a recruiter sees.
      </p>
    </div>
  );
}
