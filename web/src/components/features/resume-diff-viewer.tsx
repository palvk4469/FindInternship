"use client";

import { useState } from "react";
import { Copy, Download, FileText, Layers, ShieldCheck } from "lucide-react";

import { Alert, Badge, Button, Textarea, useAction } from "@/components/ui";
import { api } from "@/lib/api";
import type { Match, Profile, Tailored } from "@/lib/types";

function Reworded() {
  return <Badge tone="brand">Reworded</Badge>;
}

function CoverLetter({ match, tailored, onSaved }: { match: Match; tailored: Tailored; onSaved: (t: Tailored) => void }) {
  const [letter, setLetter] = useState(tailored.cover_letter);
  const save = useAction();
  return (
    <div className="flex flex-col gap-3">
      <Textarea
        label="Cover letter"
        hint="Edit freely; your words are kept as written."
        className="[&_textarea]:min-h-72"
        value={letter}
        onChange={(e) => setLetter(e.target.value)}
      />
      <div className="flex flex-wrap items-center gap-3">
        <Button
          size="sm"
          variant="secondary"
          disabled={letter === tailored.cover_letter}
          loading={save.pending}
          onClick={async () => {
            const saved = await save.run(
              () => api<Tailored>(`/matches/${match.id}/tailored/cover-letter`, { method: "PUT", json: { cover_letter: letter } }),
              "Saved.",
            );
            // Saving the letter doesn't make the resume current if the profile changed since.
            if (saved) onSaved({ ...saved, stale: tailored.stale });
          }}
        >
          Save cover letter
        </Button>
        <Button size="sm" variant="ghost" icon={<Copy className="size-3.5" />} onClick={() => navigator.clipboard.writeText(letter)}>
          Copy
        </Button>
        {save.error && <span className="text-sm text-red-600 dark:text-red-400">{save.error}</span>}
        {save.success && <span className="text-sm text-emerald-700 dark:text-emerald-400">{save.success}</span>}
      </div>
    </div>
  );
}

export function ResumeDiffViewer({
  match,
  profile,
  tailored,
  onRegenerate,
  onSaved,
  generating,
}: {
  match: Match;
  profile: Profile | null;
  tailored: Tailored;
  onRegenerate: () => void;
  onSaved: (t: Tailored) => void;
  generating?: boolean;
}) {
  const [tab, setTab] = useState<"resume" | "cover_letter">("resume");
  const facts = profile?.facts;
  const usedAi = tailored.method !== "basic";

  const entry = (kind: "experience" | "projects", id: string) =>
    kind === "experience"
      ? facts?.experience.find((e) => e.id === id)
      : facts?.projects.find((p) => p.id === id);

  const usedIds = new Set([...tailored.content.experience, ...tailored.content.projects].map((i) => i.source_id));
  const extras = [
    tailored.content.education_ids.length > 0 && "education",
    tailored.content.achievement_ids.length > 0 && "achievements",
    tailored.content.certification_ids.length > 0 && "certifications",
  ].filter(Boolean);
  const tabClass = (active: boolean) =>
    `inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
      active ? "bg-zinc-900 text-white dark:bg-white dark:text-zinc-900" : "text-zinc-500 hover:bg-zinc-100 dark:text-zinc-400 dark:hover:bg-zinc-800"
    }`;

  return (
    <div className="flex flex-col gap-4 rounded-2xl border border-zinc-200/80 bg-white p-5 shadow-xs dark:border-zinc-800/80 dark:bg-zinc-900/80">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-zinc-100 pb-4 dark:border-zinc-800">
        <div className="flex items-center gap-2">
          <button onClick={() => setTab("resume")} className={tabClass(tab === "resume")}>
            <Layers className="size-3.5" />
            Resume comparison
          </button>
          <button onClick={() => setTab("cover_letter")} className={tabClass(tab === "cover_letter")}>
            <FileText className="size-3.5" />
            Cover letter
          </button>
        </div>
        <div className="flex items-center gap-2">
          <a href={`/api/matches/${match.id}/tailored/pdf`} target="_blank" rel="noreferrer">
            <Button size="sm" variant="secondary" icon={<Download className="size-3.5" />}>
              Download PDF
            </Button>
          </a>
          <Button size="sm" variant="outline" loading={generating} onClick={onRegenerate}>
            Regenerate
          </Button>
        </div>
      </div>

      {tailored.stale && (
        <Alert tone="warning">Your profile changed after this was created. Regenerate it so the resume matches your current facts.</Alert>
      )}

      <div className="flex items-start gap-2 rounded-xl border border-zinc-200/80 bg-zinc-50/70 px-3.5 py-2.5 text-sm text-zinc-700 dark:border-zinc-800 dark:bg-zinc-950/40 dark:text-zinc-300">
        <ShieldCheck className="mt-0.5 size-4 shrink-0 text-emerald-600 dark:text-emerald-400" />
        <span>
          {usedAi
            ? "Rewritten by AI from your confirmed facts. Added numbers, tools and skills are undone automatically, but please read it through: not every phrase can be checked."
            : "Reordered for this job using your own wording. No AI was used."}
        </span>
      </div>

      {tailored.issues.length > 0 && (
        <details className="rounded-xl border border-amber-200/70 bg-amber-50/70 p-3 text-sm text-amber-900 dark:border-amber-900/40 dark:bg-amber-950/40 dark:text-amber-200">
          <summary className="cursor-pointer font-medium">
            Kept it truthful: {tailored.issues.length} change{tailored.issues.length === 1 ? "" : "s"} undone
          </summary>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-xs">
            {tailored.issues.map((i, n) => (
              <li key={n}>
                <strong>{i.where}:</strong> {i.problem} → {i.action}
              </li>
            ))}
          </ul>
        </details>
      )}

      {tab === "resume" && (
        <div className="grid gap-4 lg:grid-cols-2">
          <div className="flex flex-col gap-3 rounded-xl border border-zinc-200/70 bg-zinc-50/50 p-4 dark:border-zinc-800 dark:bg-zinc-950/40">
            <h4 className="border-b border-zinc-200/50 pb-2 text-xs font-bold tracking-wider text-zinc-500 uppercase dark:border-zinc-800 dark:text-zinc-400">
              Your confirmed facts
            </h4>
            <div className="flex flex-col gap-4 text-sm leading-relaxed">
              {facts?.summary && <p className="text-zinc-600 dark:text-zinc-400">{facts.summary}</p>}
              <div className="flex flex-wrap gap-1">
                {facts?.skills.map((s) => (
                  <span key={s} className="rounded-md bg-zinc-200/60 px-2 py-0.5 text-xs text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300">
                    {s}
                  </span>
                ))}
              </div>
              {facts?.experience.map((exp) => (
                <div key={exp.id} className="border-t border-zinc-200/40 pt-2.5 dark:border-zinc-800/60">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-semibold text-zinc-900 dark:text-white">{exp.title}, {exp.company}</span>
                    {!usedIds.has(exp.id) && <Badge>Left out</Badge>}
                  </div>
                  <ul className="mt-1 list-disc space-y-1 pl-4 text-zinc-600 dark:text-zinc-400">
                    {exp.bullets.map((b) => <li key={b.id}>{b.text}</li>)}
                  </ul>
                </div>
              ))}
              {facts?.projects.map((proj) => (
                <div key={proj.id} className="border-t border-zinc-200/40 pt-2.5 dark:border-zinc-800/60">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-semibold text-zinc-900 dark:text-white">{proj.name}</span>
                    {!usedIds.has(proj.id) && <Badge>Left out</Badge>}
                  </div>
                  {proj.tech.length > 0 && <p className="text-xs text-zinc-500 dark:text-zinc-400">{proj.tech.join(", ")}</p>}
                  <ul className="mt-1 list-disc space-y-1 pl-4 text-zinc-600 dark:text-zinc-400">
                    {proj.bullets.map((b) => <li key={b.id}>{b.text}</li>)}
                  </ul>
                </div>
              ))}
            </div>
          </div>

          <div className="flex flex-col gap-3 rounded-xl border border-indigo-200/50 bg-indigo-50/20 p-4 dark:border-indigo-950/60 dark:bg-indigo-950/10">
            <h4 className="border-b border-indigo-100 pb-2 text-xs font-bold tracking-wider text-indigo-950 uppercase dark:border-indigo-900/40 dark:text-indigo-300">
              For {match.job.company}
            </h4>
            <div className="flex flex-col gap-4 text-sm leading-relaxed">
              {tailored.content.summary && (
                <div>
                  <p className="text-zinc-700 dark:text-zinc-300">{tailored.content.summary}</p>
                  {facts && tailored.content.summary !== facts.summary && <div className="mt-1"><Reworded /></div>}
                </div>
              )}
              <div className="flex flex-wrap gap-1">
                {tailored.content.skills.map((s) => (
                  <span key={s} className="rounded-md border border-indigo-200 bg-white px-2 py-0.5 text-xs font-medium text-indigo-800 dark:border-indigo-800 dark:bg-zinc-900 dark:text-indigo-300">
                    {s}
                  </span>
                ))}
              </div>
              {(["experience", "projects"] as const).map((kind) =>
                tailored.content[kind].map((item) => {
                  const e = entry(kind, item.source_id);
                  if (!e) return null;
                  const heading = "company" in e ? `${e.title}, ${e.company}` : e.name;
                  return (
                    <div key={item.source_id} className="border-t border-indigo-100 pt-2.5 dark:border-indigo-900/40">
                      <span className="font-semibold text-zinc-900 dark:text-white">{heading}</span>
                      <ul className="mt-1 list-disc space-y-1 pl-4 text-zinc-700 dark:text-zinc-300">
                        {item.bullets.map((b) => {
                          const changed = e.bullets.find((o) => o.id === b.source_id)?.text !== b.text;
                          return (
                            <li key={b.source_id}>
                              {b.text} {changed && <Reworded />}
                            </li>
                          );
                        })}
                      </ul>
                    </div>
                  );
                }),
              )}
              {extras.length > 0 && (
                <p className="border-t border-indigo-100 pt-2.5 text-xs text-zinc-500 dark:border-indigo-900/40 dark:text-zinc-400">
                  The PDF also includes your {extras.join(", ")}, exactly as confirmed.
                </p>
              )}
            </div>
          </div>
        </div>
      )}

      {tab === "cover_letter" && <CoverLetter match={match} tailored={tailored} onSaved={onSaved} />}
    </div>
  );
}
