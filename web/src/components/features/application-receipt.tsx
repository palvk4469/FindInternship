"use client";

import { Camera, FileText, Receipt } from "lucide-react";

import { SOURCE_NAMES, applySite, safeHref } from "@/lib/format";
import type { Application } from "@/lib/types";

const day = (iso: string) => new Date(iso).toLocaleDateString([], { day: "numeric", month: "short", year: "numeric" });
const at = (iso: string) =>
  new Date(iso).toLocaleString([], { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

function lead(posted: string, applied: string): string {
  const days = Math.floor((new Date(applied).getTime() - new Date(posted).getTime()) / 86_400_000);
  if (days <= 0) return "the day it was posted";
  return days === 1 ? "1 day after it was posted" : `${days} days after it was posted`;
}

function how(app: Application): string {
  if (app.channel === "email") return `Emailed to ${app.to_address} from your own inbox.`;
  if (app.channel === "form") {
    const where = SOURCE_NAMES[app.job.source] ?? "the company's";
    return app.student_submits
      ? `You submitted the ${where} form, filled in by FindIntern.`
      : `FindIntern submitted the ${where} form for you.`;
  }
  return `You applied on ${applySite(app.job)}.`;
}

/** What went out, to whom and when, for an application that's been sent. Everything here is
 *  the record FindIntern kept at the time, not a fresh draft. */
export function ApplicationReceipt({ app }: { app: Application }) {
  const posted = app.job.posted_at ?? app.job.first_seen;
  const answers = app.form_plan.filter((i) => ["filled", "review"].includes(i.status) && i.kind !== "file");

  return (
    <section aria-label="Receipt" className="flex flex-col gap-3 rounded-xl border border-separator bg-surface p-4">
      <h3 className="flex items-center gap-1.5 text-xs font-semibold tracking-wide text-label-2 uppercase">
        <Receipt className="size-3.5" /> Receipt
      </h3>
      <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 text-[13px]">
        <dt className="text-label-3">{app.job.posted_at ? "Posted" : "Found"}</dt>
        <dd className="text-label">{day(posted)}</dd>
        {app.submitted_at && (
          <>
            <dt className="text-label-3">Applied</dt>
            <dd className="text-label">
              {at(app.submitted_at)} <span className="text-label-3">· {lead(posted, app.submitted_at)}</span>
            </dd>
          </>
        )}
        <dt className="text-label-3">How</dt>
        <dd className="text-label">{how(app)}</dd>
        {app.replied_at && (
          <>
            <dt className="text-label-3">Reply</dt>
            <dd className="text-label">{at(app.replied_at)}</dd>
          </>
        )}
      </dl>

      <details className="rounded-lg border border-separator p-3">
        <summary className="cursor-pointer text-xs font-semibold text-label-2 hover:text-label">
          {app.channel === "handoff" ? "The cover letter FindIntern prepared" : "Exactly what was sent"}
        </summary>
        <div className="mt-3 flex flex-col gap-3 text-xs leading-relaxed text-label-2">
          {app.channel === "email" && app.subject && (
            <p>
              <span className="font-semibold text-label">Subject:</span> {app.subject}
            </p>
          )}
          {app.channel === "form" && answers.length > 0 && (
            <dl className="flex flex-col gap-2">
              {answers.map((i) => (
                <div key={i.key}>
                  <dt className="font-semibold text-label">{i.label}</dt>
                  <dd className="whitespace-pre-wrap">{i.source === "cover_letter" ? "Your cover letter (below)" : i.value}</dd>
                </div>
              ))}
            </dl>
          )}
          {app.body && <pre className="font-sans whitespace-pre-wrap">{app.body}</pre>}
          {app.channel === "handoff" && (
            <p className="text-label-3">If you changed it on {applySite(app.job)}, their copy is the one they got.</p>
          )}
        </div>
      </details>

      <div className="flex flex-wrap gap-3 text-xs font-semibold">
        {app.has_resume && (
          <a
            className="inline-flex items-center gap-1 text-tint hover:underline"
            href={`/api/applications/${app.id}/resume`}
            target="_blank"
            rel="noreferrer"
          >
            <FileText className="size-3.5" /> Resume that was sent
          </a>
        )}
        {app.has_screenshot && (
          <a
            className="inline-flex items-center gap-1 text-tint hover:underline"
            href={`/api/applications/${app.id}/screenshot`}
            target="_blank"
            rel="noreferrer"
          >
            <Camera className="size-3.5" /> Form after submitting
          </a>
        )}
        {app.form_url && (
          <a
            className="inline-flex items-center gap-1 text-label-2 hover:underline"
            href={safeHref(app.form_url)}
            target="_blank"
            rel="noreferrer"
          >
            The form
          </a>
        )}
      </div>
    </section>
  );
}
