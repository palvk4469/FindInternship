"use client";

import Link from "next/link";
import { useEffect, useId, useState } from "react";
import {
  BookOpen,
  Check,
  Clock,
  Copy,
  Download,
  ExternalLink,
  History,
  Mail,
  Send,
} from "lucide-react";

import { ApplicationReceipt } from "@/components/features/application-receipt";
import { rememberHandoff } from "@/components/features/apply-check";
import { ExtensionTip } from "@/components/features/extension-tip";
import { FormKit } from "@/components/features/form-kit";
import { Alert, Badge, Button, Input, Toggle, cx, useAction } from "@/components/ui";
import { api } from "@/lib/api";
import { APPLICATIONS_CHANGED, STATUS_LABEL, STATUS_TONE } from "@/lib/applications";
import { applySite, safeHref } from "@/lib/format";
import type { Application, ApplicationDetail, ApplicationResult } from "@/lib/types";

const RESULTS: { value: Exclude<ApplicationResult, "">; label: string; on: string }[] = [
  { value: "interview", label: "Interview", on: "border-indigo-500 bg-indigo-500/12 text-indigo-700 dark:text-indigo-300" },
  { value: "offer", label: "Offer", on: "border-emerald-500 bg-emerald-500/12 text-emerald-700 dark:text-emerald-300" },
  { value: "accepted", label: "Accepted", on: "border-emerald-600 bg-emerald-600/15 text-emerald-800 dark:text-emerald-200" },
  { value: "rejected", label: "Rejected", on: "border-zinc-400 bg-fill-strong text-label-2" },
];

export function ApplicationPanel({ application, onChange }: { application: Application; onChange: (a: Application) => void }) {
  const [app, setApp] = useState(application);
  const [subject, setSubject] = useState(application.subject);
  const [body, setBody] = useState(application.body);
  const [override, setOverride] = useState(false);
  const [timeline, setTimeline] = useState<ApplicationDetail["events"] | null>(null);
  const [copied, setCopied] = useState(false);
  const act = useAction();
  const bodyId = useId();

  useEffect(() => {
    // Keep local edits in sync when the parent passes a fresher copy.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setApp(application);
  }, [application]);

  // The worker writes the cover letter (and reads a form) after the tap: check back every few
  // seconds until it's done. A hand-off can be opened meanwhile; its letter arrives here.
  const drafting = app.channel === "handoff" && app.status === "needs_action" && !app.body && !app.error;
  useEffect(() => {
    if (app.status !== "preparing" && !drafting) return;
    const started = Date.now();
    const t = setInterval(async () => {
      if (drafting && Date.now() - started > 120_000) return clearInterval(t);
      // A failed check just tries again on the next tick.
      const fresh = await api<Application>(`/applications/${app.id}`).catch(() => null);
      if (fresh && (fresh.status !== app.status || fresh.body !== app.body || fresh.error !== app.error)) {
        setApp(fresh);
        onChange(fresh);
      }
    }, 4000);
    return () => clearInterval(t);
  }, [app.id, app.status, app.body, app.error, drafting, onChange]);

  const update = (next: Application) => {
    setApp(next);
    onChange(next);
    window.dispatchEvent(new Event(APPLICATIONS_CHANGED));
  };

  const mark = (action: "applied" | "skip" | "withdraw" | "reopen") =>
    act.run(() => api<Application>(`/applications/${app.id}/mark`, { json: { action } })).then((a) => a && update(a));

  const setResult = (result: ApplicationResult) =>
    act
      .run(() => api<Application>(`/applications/${app.id}/result`, { method: "PUT", json: { result } }))
      .then((a) => a && update(a));

  // Written with the cover letter: a hand-off still being drafted has none yet.
  const pdfUrl = app.match_id && (app.body || app.channel !== "handoff") ? `/api/matches/${app.match_id}/tailored/pdf` : null;
  const cooldown = app.warnings.some((w) => w.includes("days"));
  const editable = app.channel === "email" && ["ready", "needs_action", "failed"].includes(app.status);

  return (
    <div className="flex flex-col gap-4 rounded-2xl border border-separator bg-fill p-5 text-sm">
      {/* Status Bar */}
      <div className="flex flex-wrap items-center gap-2 border-b border-separator pb-3">
        <Badge tone={STATUS_TONE[app.status]}>{STATUS_LABEL[app.status]}</Badge>
        {app.auto && <Badge tone="brand">Auto</Badge>}
        {app.status === "queued" && app.scheduled_at && (
          <span className="inline-flex items-center gap-1 text-xs text-zinc-500">
            <Clock className="size-3 text-amber-500" />
            Scheduled for {new Date(app.scheduled_at).toLocaleTimeString()}
          </span>
        )}
        {app.submitted_at && app.status === "submitted" && (
          <span className="text-xs text-zinc-500">
            Submitted {new Date(app.submitted_at).toLocaleDateString()}
          </span>
        )}
        <div className="ml-auto flex items-center gap-2">
          {/* Prepare before the reply comes, not after. */}
          {!["skipped", "failed", "withdrawn"].includes(app.status) && (
            <Link
              href={`/prep?application=${app.id}`}
              className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-xs font-semibold text-indigo-600 hover:bg-indigo-500/10 dark:text-indigo-400"
            >
              <BookOpen className="size-3" />
              <span>Interview prep</span>
            </Link>
          )}
          {pdfUrl && (
            <a
              href={pdfUrl}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-xs font-semibold text-zinc-700 hover:bg-fill-strong dark:text-zinc-300"
            >
              <Download className="size-3" />
              <span>Tailored PDF</span>
            </a>
          )}
        </div>
      </div>

      {["submitted", "replied"].includes(app.status) && (
        <div className="flex flex-wrap items-center gap-2" role="group" aria-label="What came of this application">
          <span className="text-xs font-medium text-label-2">What came of it?</span>
          {RESULTS.map((r) => (
            <button
              key={r.value}
              type="button"
              aria-pressed={app.result === r.value}
              disabled={act.pending}
              onClick={() => setResult(app.result === r.value ? "" : r.value)}
              className={cx(
                "pressable rounded-full border px-3 py-1 text-xs font-semibold transition-colors",
                app.result === r.value ? r.on : "border-separator text-label-2 hover:border-tint/50",
              )}
            >
              {r.label}
            </button>
          ))}
          {(app.result === "offer" || app.result === "accepted") && (
            <span className="text-xs text-emerald-700 dark:text-emerald-400">Congratulations!</span>
          )}
        </div>
      )}

      {app.action_reason && app.status === "needs_action" && (
        // Finishing on another site is the normal path, not a problem.
        <Alert tone={app.channel === "handoff" ? "info" : "warning"}>{app.action_reason}</Alert>
      )}
      {app.error && ["failed", "queued"].includes(app.status) && (
        <Alert tone="error">{app.error}</Alert>
      )}
      {app.warnings.map((w) => (
        <Alert key={w} tone="warning">{w}</Alert>
      ))}
      {act.error && <Alert tone="error">{act.error}</Alert>}

      {["submitted", "replied"].includes(app.status) ? (
        <ApplicationReceipt app={app} />
      ) : app.status === "preparing" ? (
        <div className="flex items-center gap-3 py-6 text-xs text-zinc-500">
          <div className="size-4 animate-spin rounded-full border-2 border-zinc-900 border-t-transparent dark:border-white" />
          <span>
            {app.channel === "email"
              ? "Writing your email and tailoring your resume. This usually takes under a minute."
              : "Reading the application form and drafting your answers. This usually takes a minute or two."}
          </span>
        </div>
      ) : app.channel === "email" ? (
        <div className="flex flex-col gap-3.5">
          <div className="flex items-center gap-2 rounded-xl border glass px-3.5 py-2 text-xs">
            <Mail className="size-3.5 text-zinc-400" />
            <span className="text-zinc-500">To:</span>
            <strong className="text-zinc-800 dark:text-zinc-200">{app.to_address}</strong>
          </div>

          <Input
            label="Subject line"
            value={subject}
            disabled={!editable}
            onChange={(e) => setSubject(e.target.value)}
          />

          <div className="flex flex-col gap-1.5">
            <label htmlFor={bodyId} className="text-xs font-semibold text-zinc-700 dark:text-zinc-300">
              Email message
            </label>
            <textarea
              id={bodyId}
              className="min-h-52 w-full rounded-xl border field p-3.5 font-sans text-xs leading-relaxed outline-none disabled:opacity-80"
              value={body}
              disabled={!editable}
              onChange={(e) => setBody(e.target.value)}
            />
          </div>

          {editable && (
            <div className="flex flex-wrap items-center gap-3 pt-1">
              {cooldown && (
                <Toggle
                  label="Override company cooldown"
                  hint="You applied to this company recently."
                  checked={override}
                  onChange={setOverride}
                />
              )}
              <Button
                loading={act.pending}
                icon={<Send className="size-4" />}
                onClick={() =>
                  act
                    .run(() =>
                      api<Application>(`/applications/${app.id}/send`, {
                        json: { subject, body, override_cooldown: override },
                      }),
                    )
                    .then((a) => a && update(a))
                }
              >
                Send application email
              </Button>
              <span className="text-xs text-zinc-400">
                Sent from your own email address, with your tailored resume attached.
              </span>
            </div>
          )}
        </div>
      ) : app.channel === "form" ? (
        <div className="flex flex-col gap-3">
          <FormKit app={app} onChange={update} />
          {["ready", "needs_action"].includes(app.status) && <ExtensionTip />}
          {app.status === "ready" && !app.student_submits && (
            <div className="flex flex-wrap items-center gap-3">
              <Button
                loading={act.pending}
                onClick={() =>
                  act
                    .run(() =>
                      api<Application>(`/applications/${app.id}/send`, {
                        json: { override_cooldown: override },
                      }),
                    )
                    .then((a) => a && update(a))
                }
              >
                Submit for me
              </Button>
              {cooldown && (
                <Toggle
                  label="Apply anyway"
                  hint="You applied to this company recently."
                  checked={override}
                  onChange={setOverride}
                />
              )}
              <span className="text-xs text-zinc-500">
                FindIntern fills in the form exactly as shown and submits it.
              </span>
            </div>
          )}
          {app.has_screenshot && app.status !== "submitted" && (
            <a
              className="w-fit text-xs underline"
              href={`/api/applications/${app.id}/screenshot`}
              target="_blank"
              rel="noreferrer"
            >
              See form snapshot after submission
            </a>
          )}
          {["ready", "needs_action"].includes(app.status) && (
            <button
              className="w-fit text-xs text-zinc-400 hover:text-zinc-600 underline"
              onClick={() =>
                act
                  .run(() => api(`/applications/${app.id}/refresh-form`, { method: "POST" }))
                  .then(async (r) => {
                    if (r !== undefined) update(await api<Application>(`/applications/${app.id}`));
                  })
              }
            >
              Form questions changed? Read it again
            </button>
          )}
        </div>
      ) : (
        <div className="flex flex-col gap-3">
          <div className="flex flex-wrap gap-2">
            <a
              href={safeHref(app.job.apply_url || app.job.url)}
              target="_blank"
              rel="noreferrer"
              onClick={() =>
                rememberHandoff({ id: app.id, role: app.job.role, company: app.job.company, site: applySite(app.job) })
              }
            >
              <Button size="sm" icon={<ExternalLink className="size-3.5" />}>
                Open on {applySite(app.job)}
              </Button>
            </a>
            <Button
              size="sm"
              variant="secondary"
              loading={drafting}
              disabled={!app.body}
              icon={copied ? <Check className="size-3.5 text-emerald-500" /> : <Copy className="size-3.5" />}
              onClick={() => {
                void navigator.clipboard.writeText(app.body);
                setCopied(true);
                setTimeout(() => setCopied(false), 2000);
              }}
            >
              {drafting ? "Writing cover letter…" : copied ? "Copied" : "Copy cover letter"}
            </Button>
          </div>
          {app.channel === "handoff" && !app.body && app.error && (
            <p className="text-xs text-label-2">
              {app.error}{" "}
              {/profile details/.test(app.error) && (
                <Link href="/profile" className="font-semibold underline">
                  Check them
                </Link>
              )}
            </p>
          )}
          {app.body && (
          <details className="rounded-xl border glass p-3.5">
            <summary className="cursor-pointer text-xs font-semibold text-zinc-500 hover:text-zinc-800 dark:hover:text-zinc-200">
              View Cover Letter Draft
            </summary>
            <pre className="mt-2.5 font-sans whitespace-pre-wrap text-xs text-zinc-700 dark:text-zinc-300 leading-relaxed">
              {app.body}
            </pre>
          </details>
          )}
        </div>
      )}

      {/* Action Footer */}
      <div className="flex flex-wrap items-center gap-2 border-t border-separator pt-3">
        {["needs_action", "ready", "failed"].includes(app.status) && (
          <Button size="sm" variant="secondary" onClick={() => mark("applied")}>
            {app.student_submits ? "I submitted it" : "I applied myself"}
          </Button>
        )}
        {["ready", "queued", "needs_action", "failed"].includes(app.status) && (
          <Button size="sm" variant="ghost" onClick={() => mark("skip")}>
            {app.status === "queued" ? "Cancel sending" : "Skip job"}
          </Button>
        )}
        {app.status === "submitted" && (
          <Button size="sm" variant="ghost" onClick={() => mark("withdraw")}>
            Mark withdrawn
          </Button>
        )}
        {app.status === "skipped" && (
          <Button size="sm" variant="ghost" onClick={() => mark("reopen")}>
            Restore
          </Button>
        )}

        <button
          className="ml-auto inline-flex items-center gap-1 text-xs text-zinc-500 hover:text-zinc-900 dark:hover:text-white"
          onClick={async () =>
            setTimeline(
              timeline ? null : (await api<ApplicationDetail>(`/applications/${app.id}`)).events,
            )
          }
        >
          <History className="size-3.5" />
          <span>{timeline ? "Hide history" : "History"}</span>
        </button>
      </div>

      {timeline && (
        <ol className="flex flex-col gap-2 rounded-xl border glass p-4 text-xs">
          {timeline.map((e, i) => (
            <li key={i} className="flex items-start gap-2 text-zinc-600 dark:text-zinc-400">
              <span className="tabular-nums text-[11px] text-zinc-400 shrink-0">
                {new Date(e.at).toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" })}
              </span>
              <span>·</span>
              <span className="font-medium text-zinc-900 dark:text-white">
                {STATUS_LABEL[e.to_status as Application["status"]] ?? e.to_status}
              </span>
              {e.actor === "student" ? " (by you)" : " (system)"}
              {e.note && <span className="text-zinc-400"> — {e.note}</span>}
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}
