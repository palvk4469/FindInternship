"use client";

import { useState } from "react";

import { Alert, Badge, Button, Toggle, useAction } from "@/components/ui";
import { api } from "@/lib/api";
import type { Application, FormItem } from "@/lib/types";

const SOURCE: Record<FormItem["source"], { label: string; tone: "neutral" | "success" | "warning" }> = {
  "": { label: "", tone: "neutral" },
  profile: { label: "From your profile", tone: "success" },
  saved: { label: "Remembered", tone: "success" },
  default: { label: "Default", tone: "neutral" },
  ai: { label: "AI draft: check it", tone: "warning" },
  resume: { label: "Tailored resume", tone: "success" },
  cover_letter: { label: "Cover letter", tone: "success" },
  student: { label: "Your answer", tone: "success" },
};

function AnswerInput({ item, value, onChange }: { item: FormItem; value: string; onChange: (v: string) => void }) {
  const cls = "w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 dark:border-zinc-700 dark:bg-zinc-950";
  if (item.kind === "checkbox" && item.options.length > 1) {
    const chosen = new Set(value.split(";").map((v) => v.trim()).filter(Boolean));
    return (
      <div className="flex flex-wrap gap-3">
        {item.options.map((o) => (
          <Toggle key={o} label={o} checked={chosen.has(o)} onChange={(on) => {
            const next = new Set(chosen); if (on) next.add(o); else next.delete(o);
            onChange([...next].join("; "));
          }} />
        ))}
      </div>
    );
  }
  if (item.kind === "checkbox" && item.options.length === 1) {
    return <Toggle label={item.options[0]} checked={value === item.options[0]} onChange={(on) => onChange(on ? item.options[0] : "no")} />;
  }
  if (item.options.length) {
    return (
      <select className={cls} value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">Choose…</option>
        {item.options.map((o) => <option key={o} value={o}>{o}</option>)}
      </select>
    );
  }
  return item.kind === "textarea"
    ? <textarea className={`${cls} min-h-24`} value={value} onChange={(e) => onChange(e.target.value)} />
    : <input className={cls} value={value} onChange={(e) => onChange(e.target.value)} />;
}

/** Every question on the application form, with FindIntern's prepared answer. */
export function FormKit({ app, onChange }: { app: Application; onChange: (a: Application) => void }) {
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [remember, setRemember] = useState(true);
  const [showOptional, setShowOptional] = useState(false);
  const save = useAction();
  const visible = app.form_plan.filter((i) => showOptional || i.status !== "skipped");
  const hidden = app.form_plan.length - visible.length;
  const editable = ["ready", "needs_action"].includes(app.status);
  const copyAll = app.form_plan
    .filter((i) => i.value && i.kind !== "file")
    .map((i) => `${i.label}\n${i.value}`)
    .join("\n\n");

  async function saveAnswers() {
    const updated = await save.run(
      () => api<Application>(`/applications/${app.id}/answers`, { method: "PUT", json: { answers: drafts, remember } }),
      remember ? "Saved, and remembered for future forms." : "Saved.",
    );
    if (updated) { setDrafts({}); onChange(updated); }
  }

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap gap-2">
        <a href={app.form_url} target="_blank" rel="noreferrer"><Button variant="secondary">Open the form</Button></a>
        <Button variant="ghost" onClick={() => navigator.clipboard.writeText(copyAll)}>Copy all answers</Button>
      </div>
      <ol className="flex flex-col divide-y divide-zinc-200 rounded-lg border border-zinc-200 bg-white dark:divide-zinc-800 dark:border-zinc-800 dark:bg-zinc-950">
        {visible.map((item) => {
          const open = item.status === "needs_answer" || item.key in drafts;
          const src = SOURCE[item.source] ?? SOURCE[""];
          return (
            <li key={item.key} className="flex flex-col gap-2 p-3">
              <div className="flex flex-wrap items-start gap-2">
                <span className="flex-1 font-medium">
                  {item.label || "(unlabelled field)"}{item.required && <span className="text-red-600"> *</span>}
                </span>
                {item.status === "needs_answer" ? <Badge tone="error">Needs your answer</Badge> : src.label && <Badge tone={src.tone}>{src.label}</Badge>}
              </div>
              {item.kind === "file" ? (
                <p className="text-zinc-500">{item.value === "resume" ? "Attach your tailored resume (download above)." : item.note || "Attach a file."}</p>
              ) : open && editable ? (
                <AnswerInput item={item} value={drafts[item.key] ?? (item.value || "")} onChange={(v) => setDrafts({ ...drafts, [item.key]: v })} />
              ) : item.value ? (
                <div className="flex items-start gap-2">
                  <p className="flex-1 whitespace-pre-wrap text-zinc-700 dark:text-zinc-300">{item.value}</p>
                  <button className="text-xs text-zinc-500 underline" onClick={() => navigator.clipboard.writeText(item.value)}>Copy</button>
                  {editable && <button className="text-xs text-zinc-500 underline" onClick={() => setDrafts({ ...drafts, [item.key]: item.value })}>Edit</button>}
                </div>
              ) : (
                <p className="text-zinc-400">Left blank</p>
              )}
              {item.note && item.status !== "filled" && <p className="text-xs text-zinc-500">{item.note}</p>}
            </li>
          );
        })}
      </ol>
      {hidden > 0 && (
        <button className="w-fit text-xs text-zinc-500 underline" onClick={() => setShowOptional(!showOptional)}>
          {showOptional ? "Hide optional blank questions" : `Show ${hidden} optional question${hidden === 1 ? "" : "s"} left blank`}
        </button>
      )}
      {save.error && <Alert tone="error">{save.error}</Alert>}
      {save.success && <Alert tone="success">{save.success}</Alert>}
      {Object.keys(drafts).length > 0 && (
        <div className="flex flex-wrap items-center gap-3">
          <Button loading={save.pending} onClick={saveAnswers}>Save answers</Button>
          <Toggle label="Remember for future forms" checked={remember} onChange={setRemember} />
        </div>
      )}
    </div>
  );
}
