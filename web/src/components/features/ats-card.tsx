"use client";

import { Check, Gauge, X } from "lucide-react";

import { Badge, cx } from "@/components/ui";
import type { AtsReport } from "@/lib/types";

function tone(score: number) {
  if (score >= 80) return { ring: "stroke-emerald-500", text: "text-emerald-600 dark:text-emerald-400", word: "Strong" };
  if (score >= 60) return { ring: "stroke-amber-500", text: "text-amber-600 dark:text-amber-400", word: "Fair" };
  return { ring: "stroke-red-500", text: "text-red-600 dark:text-red-400", word: "Weak" };
}

function Ring({ score }: { score: number }) {
  const r = 26;
  const c = 2 * Math.PI * r;
  const t = tone(score);
  return (
    <div className="relative size-16 shrink-0">
      <svg viewBox="0 0 64 64" className="size-16 -rotate-90" aria-hidden>
        <circle cx="32" cy="32" r={r} fill="none" strokeWidth="6" className="stroke-fill-strong" />
        <circle
          cx="32"
          cy="32"
          r={r}
          fill="none"
          strokeWidth="6"
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={c * (1 - score / 100)}
          className={t.ring}
        />
      </svg>
      <span className={cx("absolute inset-0 flex items-center justify-center text-lg font-semibold", t.text)}>{score}</span>
    </div>
  );
}

function Chips({ items, tone: chipTone }: { items: string[]; tone: "success" | "warning" | "brand" }) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {items.map((s) => (
        <Badge key={s} tone={chipTone}>
          {s}
        </Badge>
      ))}
    </div>
  );
}

/**
 * How an applicant tracking system is likely to read this PDF: keywords from the listing, the
 * job title's words, and format checks. Read from the generated PDF's own text.
 */
export function AtsCard({ report }: { report: AtsReport }) {
  const t = tone(report.score);
  const failed = report.checks.filter((c) => !c.ok);
  return (
    <section className="flex flex-col gap-4 rounded-2xl border border-separator bg-fill p-5" aria-label="ATS check">
      <div className="flex items-center gap-4">
        <Ring score={report.score} />
        <div className="min-w-0">
          <h4 className="flex items-center gap-1.5 text-sm font-semibold text-label">
            <Gauge className="size-4 text-label-3" /> ATS check: <span className={t.text}>{t.word}</span>
          </h4>
          <p className="mt-1 text-xs leading-relaxed text-label-2">
            Read from this PDF the way applicant tracking systems read it.
            {report.keyword_score !== null && <> Keywords {report.keyword_score}%.</>} Job title {report.title_score}%. Format{" "}
            {report.checks.length - failed.length}/{report.checks.length}.
          </p>
        </div>
      </div>

      {report.added.length > 0 && (
        <div className="flex flex-col gap-1.5">
          <p className="text-xs font-medium text-label">Added from your profile because this job asks for them</p>
          <Chips items={report.added} tone="brand" />
        </div>
      )}
      {report.matched.length > 0 && (
        <div className="flex flex-col gap-1.5">
          <p className="text-xs font-medium text-label">Keywords the listing asks for that your resume shows</p>
          <Chips items={report.matched} tone="success" />
        </div>
      )}
      {report.missing.length > 0 && (
        <div className="flex flex-col gap-1.5">
          <p className="text-xs font-medium text-label">Asked for, but not in your profile</p>
          <Chips items={report.missing} tone="warning" />
          <p className="text-xs leading-relaxed text-label-3">
            If you have really used one of these, add it where you used it on Profile, then tailor again. If you haven&apos;t, leave
            it out: you would be asked about it in the interview.
          </p>
        </div>
      )}

      <ul className="flex flex-col gap-1.5">
        {report.checks.map((c) => (
          <li key={c.label} className="flex items-start gap-2 text-xs">
            {c.ok ? (
              <Check className="mt-px size-3.5 shrink-0 text-emerald-500" />
            ) : (
              <X className="mt-px size-3.5 shrink-0 text-red-500" />
            )}
            <span className={c.ok ? "text-label-2" : "text-label"}>
              {c.label}
              {!c.ok && c.tip && <span className="block text-label-3">{c.tip}</span>}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}
