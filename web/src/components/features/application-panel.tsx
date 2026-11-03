"use client";

import { useEffect, useState } from "react";

import { FormKit } from "@/components/features/form-kit";
import { Alert, Badge, Button, Input, Toggle, useAction } from "@/components/ui";
import { api } from "@/lib/api";
import { STATUS_LABEL, STATUS_TONE } from "@/lib/applications";
import type { Application, ApplicationDetail } from "@/lib/types";

export function ApplicationPanel({ application, onChange }: { application: Application; onChange: (a: Application) => void }) {
  const [app, setApp] = useState(application);
  const [subject, setSubject] = useState(application.subject);
  const [body, setBody] = useState(application.body);
  const [override, setOverride] = useState(false);
  const [timeline, setTimeline] = useState<ApplicationDetail["events"] | null>(null);
  const act = useAction();

  useEffect(() => {
    // Keep local edits in sync when the parent passes a fresher copy.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setApp(application);
  }, [application]);

  // While the worker reads the form, check back every few seconds.
  useEffect(() => {
    if (app.status !== "preparing") return;
    const t = setInterval(async () => {
      const fresh = await api<Application>(`/applications/${app.id}`);
      if (fresh.status !== "preparing") { setApp(fresh); onChange(fresh); }
    }, 4000);
    return () => clearInterval(t);
  }, [app.id, app.status, onChange]);

  const update = (next: Application) => { setApp(next); onChange(next); };
  const mark = (action: "applied" | "skip" | "withdraw" | "reopen") =>
    act.run(() => api<Application>(`/applications/${app.id}/mark`, { json: { action } })).then((a) => a && update(a));
  const pdfUrl = app.match_id ? `/api/matches/${app.match_id}/tailored/pdf` : null;
  const cooldown = app.warnings.some((w) => w.includes("days"));
  const editable = app.channel === "email" && ["ready", "needs_action", "failed"].includes(app.status);

  return (
    <div className="flex flex-col gap-4 rounded-xl bg-zinc-50 p-4 text-sm dark:bg-zinc-900">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone={STATUS_TONE[app.status]}>{STATUS_LABEL[app.status]}</Badge>
        {app.auto && <Badge>Auto mode</Badge>}
        {app.status === "queued" && app.scheduled_at && <span className="text-zinc-500">Goes out around {new Date(app.scheduled_at).toLocaleTimeString()}</span>}
        {app.submitted_at && app.status === "submitted" && <span className="text-zinc-500">Applied {new Date(app.submitted_at).toLocaleString()}</span>}
        {pdfUrl && <a href={pdfUrl} target="_blank" rel="noreferrer" className="ml-auto underline">Resume PDF</a>}
      </div>
      {app.action_reason && app.status === "needs_action" && <Alert tone="warning">{app.action_reason}</Alert>}
      {app.error && ["failed", "queued"].includes(app.status) && <Alert tone="error">{app.error}</Alert>}
      {app.warnings.map((w) => <Alert key={w} tone="warning">{w}</Alert>)}
      {act.error && <Alert tone="error">{act.error}</Alert>}

      {app.status === "preparing" ? (
        <p className="text-zinc-600 dark:text-zinc-400">Reading the application form and preparing your answers… this takes under a minute.</p>
      ) : app.channel === "email" ? (
        <div className="flex flex-col gap-3">
          <p>To: <strong>{app.to_address}</strong></p>
          <Input label="Subject" value={subject} disabled={!editable} onChange={(e) => setSubject(e.target.value)} />
          <label className="flex flex-col gap-1.5">
            <span className="font-medium">Email (your cover letter)</span>
            <textarea
              className="min-h-56 rounded-lg border border-zinc-300 bg-white p-3 dark:border-zinc-700 dark:bg-zinc-950"
              value={body}
              disabled={!editable}
              onChange={(e) => setBody(e.target.value)}
            />
          </label>
          {editable && (
            <div className="flex flex-wrap items-center gap-3">
              {cooldown && <Toggle label="Apply anyway" hint="You contacted this company recently." checked={override} onChange={setOverride} />}
              <Button
                loading={act.pending}
                onClick={() =>
                  act.run(() => api<Application>(`/applications/${app.id}/send`, { json: { subject, body, override_cooldown: override } }))
                    .then((a) => a && update(a))
                }
              >
                Send application
              </Button>
              <span className="text-xs text-zinc-500">Sent from your own email with your tailored resume attached, within a few minutes.</span>
            </div>
          )}
        </div>
      ) : app.channel === "form" ? (
        <div className="flex flex-col gap-3">
          <FormKit app={app} onChange={update} />
          {app.status === "ready" && !app.student_submits && (
            <div className="flex flex-wrap items-center gap-3">
              <Button
                loading={act.pending}
                onClick={() => act.run(() => api<Application>(`/applications/${app.id}/send`, { json: { override_cooldown: override } })).then((a) => a && update(a))}
              >
                Submit for me
              </Button>
              {cooldown && <Toggle label="Apply anyway" hint="You applied to this company recently." checked={override} onChange={setOverride} />}
              <span className="text-xs text-zinc-500">FindIntern fills in the form exactly as shown and submits it.</span>
            </div>
          )}
          {app.has_screenshot && (
            <a className="w-fit underline" href={`/api/applications/${app.id}/screenshot`} target="_blank" rel="noreferrer">See the form after submitting</a>
          )}
          {["ready", "needs_action"].includes(app.status) && (
            <button
              className="w-fit text-xs text-zinc-500 underline"
              onClick={() => act.run(() => api(`/applications/${app.id}/refresh-form`, { method: "POST" })).then(async () => update(await api<Application>(`/applications/${app.id}`)))}
            >
              Form changed? Read it again
            </button>
          )}
        </div>
      ) : (
        <div className="flex flex-col gap-3">
          <div className="flex flex-wrap gap-2">
            <a href={app.job.apply_url || app.job.url} target="_blank" rel="noreferrer">
              <Button>Open application form</Button>
            </a>
            <Button variant="secondary" onClick={() => navigator.clipboard.writeText(app.body)}>Copy cover letter</Button>
          </div>
          <details>
            <summary className="cursor-pointer text-zinc-500">Cover letter</summary>
            <pre className="mt-2 font-sans whitespace-pre-wrap">{app.body}</pre>
          </details>
        </div>
      )}

      <div className="flex flex-wrap gap-2 border-t border-zinc-200 pt-3 dark:border-zinc-800">
        {["needs_action", "ready", "failed"].includes(app.status) && <Button variant="secondary" onClick={() => mark("applied")}>{app.student_submits ? "I submitted it" : "I applied myself"}</Button>}
        {["ready", "queued", "needs_action", "failed"].includes(app.status) && <Button variant="ghost" onClick={() => mark("skip")}>{app.status === "queued" ? "Cancel sending" : "Skip"}</Button>}
        {app.status === "submitted" && <Button variant="ghost" onClick={() => mark("withdraw")}>Mark withdrawn</Button>}
        {app.status === "skipped" && <Button variant="ghost" onClick={() => mark("reopen")}>Reopen</Button>}
        <button
          className="ml-auto text-zinc-500 hover:text-zinc-900 dark:hover:text-white"
          onClick={async () => setTimeline(timeline ? null : (await api<ApplicationDetail>(`/applications/${app.id}`)).events)}
        >
          {timeline ? "Hide history" : "History"}
        </button>
      </div>
      {timeline && (
        <ol className="flex flex-col gap-1 border-l border-zinc-300 pl-4 text-xs dark:border-zinc-700">
          {timeline.map((e, i) => (
            <li key={i}>
              <span className="text-zinc-500">{new Date(e.at).toLocaleString()}</span> · {STATUS_LABEL[e.to_status as Application["status"]] ?? e.to_status}
              {e.actor === "student" ? " (you)" : ""}{e.note ? `: ${e.note}` : ""}
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}
