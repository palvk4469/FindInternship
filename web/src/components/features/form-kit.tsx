"use client";

import { useState } from "react";
import { Check, Copy, Edit2, ExternalLink, FileText, ChevronDown, ChevronUp } from "lucide-react";

import { Alert, Badge, Button, Toggle, useAction } from "@/components/ui";
import { api } from "@/lib/api";
import { safeHref } from "@/lib/format";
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
  const cls =
    "w-full rounded-xl border border-zinc-200 bg-white px-3.5 py-2 text-sm shadow-xs outline-none transition-all " +
    "placeholder:text-zinc-400 focus:border-zinc-900 focus:ring-2 focus:ring-zinc-900/10 " +
    "dark:border-zinc-800 dark:bg-zinc-900 dark:focus:border-zinc-400 dark:focus:ring-white/10";

  if (item.kind === "checkbox" && item.options.length > 1) {
    const chosen = new Set(value.split(";").map((v) => v.trim()).filter(Boolean));
    return (
      <div className="flex flex-wrap gap-3">
        {item.options.map((o) => (
          <Toggle
            key={o}
            label={o}
            checked={chosen.has(o)}
            onChange={(on) => {
              const next = new Set(chosen);
              if (on) next.add(o);
              else next.delete(o);
              onChange([...next].join("; "));
            }}
          />
        ))}
      </div>
    );
  }
  if (item.kind === "checkbox" && item.options.length === 1) {
    return (
      <Toggle
        label={item.options[0]}
        checked={value === item.options[0]}
        onChange={(on) => onChange(on ? item.options[0] : "no")}
      />
    );
  }
  if (item.options.length) {
    return (
      <select aria-label={item.label} className={cls} value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">Choose…</option>
        {item.options.map((o) => (
          <option key={o} value={o}>
            {o}
          </option>
        ))}
      </select>
    );
  }
  return item.kind === "textarea" ? (
    <textarea aria-label={item.label} className={`${cls} min-h-24`} value={value} onChange={(e) => onChange(e.target.value)} />
  ) : (
    <input aria-label={item.label} className={cls} value={value} onChange={(e) => onChange(e.target.value)} />
  );
}

/** Every question on the application form, with FindIntern's prepared answer. */
export function FormKit({ app, onChange }: { app: Application; onChange: (a: Application) => void }) {
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [remember, setRemember] = useState(true);
  const [showOptional, setShowOptional] = useState(false);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const [copiedAll, setCopiedAll] = useState(false);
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
    if (updated) {
      setDrafts({});
      onChange(updated);
    }
  }

  function handleCopy(key: string, text: string) {
    void navigator.clipboard.writeText(text);
    setCopiedKey(key);
    setTimeout(() => setCopiedKey(null), 2000);
  }

  function handleCopyAll() {
    void navigator.clipboard.writeText(copyAll);
    setCopiedAll(true);
    setTimeout(() => setCopiedAll(false), 2000);
  }

  return (
    <div className="flex flex-col gap-3.5">
      <div className="flex flex-wrap items-center gap-2">
        <a href={safeHref(app.form_url)} target="_blank" rel="noreferrer">
          <Button size="sm" variant="secondary" icon={<ExternalLink className="size-3.5" />}>
            Open the form
          </Button>
        </a>
        <Button
          size="sm"
          variant="outline"
          icon={copiedAll ? <Check className="size-3.5 text-emerald-500" /> : <Copy className="size-3.5" />}
          onClick={handleCopyAll}
        >
          {copiedAll ? "Copied all!" : "Copy all answers"}
        </Button>
      </div>

      <ol className="flex flex-col divide-y divide-zinc-200/80 rounded-2xl border border-zinc-200/80 bg-white shadow-xs dark:divide-zinc-800/80 dark:border-zinc-800/80 dark:bg-zinc-950">
        {visible.map((item) => {
          const open = item.status === "needs_answer" || item.key in drafts;
          const src = SOURCE[item.source] ?? SOURCE[""];
          const isCopied = copiedKey === item.key;
          return (
            <li key={item.key} className="flex flex-col gap-2 p-4">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <span className="font-semibold text-zinc-900 dark:text-zinc-100 text-sm">
                  {item.label || "(unlabelled field)"}
                  {item.required && <span className="text-red-500"> *</span>}
                </span>
                {item.status === "needs_answer" ? (
                  <Badge tone="error" pulse>Needs your answer</Badge>
                ) : (
                  src.label && <Badge tone={src.tone}>{src.label}</Badge>
                )}
              </div>

              {item.kind === "file" ? (
                <div className="flex items-center gap-2 rounded-xl bg-zinc-50 px-3 py-2 text-xs text-zinc-600 dark:bg-zinc-900/60 dark:text-zinc-400">
                  <FileText className="size-4 shrink-0 text-zinc-400" />
                  <span>{item.value === "resume" ? "Attach your tailored resume (download above)." : item.note || "Attach a file."}</span>
                </div>
              ) : open && editable ? (
                <AnswerInput
                  item={item}
                  value={drafts[item.key] ?? (item.value || "")}
                  onChange={(v) => setDrafts({ ...drafts, [item.key]: v })}
                />
              ) : item.value ? (
                <div className="flex items-start justify-between gap-3 rounded-xl bg-zinc-50/70 p-3 text-xs dark:bg-zinc-900/40">
                  <p className="flex-1 whitespace-pre-wrap leading-relaxed text-zinc-800 dark:text-zinc-200">
                    {item.value}
                  </p>
                  <div className="flex items-center gap-1 shrink-0">
                    <button
                      type="button"
                      className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-xs font-medium text-zinc-600 hover:bg-zinc-200/60 dark:text-zinc-400 dark:hover:bg-zinc-800"
                      onClick={() => handleCopy(item.key, item.value)}
                    >
                      {isCopied ? <Check className="size-3 text-emerald-500" /> : <Copy className="size-3" />}
                      <span>{isCopied ? "Copied" : "Copy"}</span>
                    </button>
                    {editable && (
                      <button
                        type="button"
                        className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-xs font-medium text-zinc-600 hover:bg-zinc-200/60 dark:text-zinc-400 dark:hover:bg-zinc-800"
                        onClick={() => setDrafts({ ...drafts, [item.key]: item.value })}
                      >
                        <Edit2 className="size-3" />
                        <span>Edit</span>
                      </button>
                    )}
                  </div>
                </div>
              ) : (
                <p className="text-xs text-zinc-400 italic">Left blank</p>
              )}

              {item.note && item.status !== "filled" && (
                <p className="text-xs text-zinc-500 dark:text-zinc-400">{item.note}</p>
              )}
            </li>
          );
        })}
      </ol>

      {hidden > 0 && (
        <button
          type="button"
          className="inline-flex items-center gap-1 w-fit text-xs font-medium text-zinc-500 hover:text-zinc-800 dark:hover:text-zinc-200"
          onClick={() => setShowOptional(!showOptional)}
        >
          {showOptional ? <ChevronUp className="size-3" /> : <ChevronDown className="size-3" />}
          <span>{showOptional ? "Hide optional blank questions" : `Show ${hidden} optional question${hidden === 1 ? "" : "s"} left blank`}</span>
        </button>
      )}

      {save.error && <Alert tone="error">{save.error}</Alert>}
      {save.success && <Alert tone="success">{save.success}</Alert>}

      {Object.keys(drafts).length > 0 && (
        <div className="flex flex-wrap items-center gap-3 pt-2">
          <Button loading={save.pending} onClick={saveAnswers}>
            Save answers
          </Button>
          <Toggle label="Remember for future forms" checked={remember} onChange={setRemember} />
        </div>
      )}
    </div>
  );
}
