"use client";

import { useEffect, useState } from "react";

import { Alert, Badge, Button, useAction } from "@/components/ui";
import { ApiError, api } from "@/lib/api";
import type { Match, Profile, Tailored } from "@/lib/types";

/** Shows the tailored resume (as references into the student's facts) and the cover letter. */
export function TailorPanel({ match, onTailored }: { match: Match; onTailored: () => void }) {
  const [tailored, setTailored] = useState<Tailored | null>(null);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [letter, setLetter] = useState("");
  const gen = useAction();
  const save = useAction();

  useEffect(() => {
    void api<Profile>("/profile").then(setProfile);
    if (match.has_tailored) {
      void api<Tailored>(`/matches/${match.id}/tailored`)
        .then((t) => { setTailored(t); setLetter(t.cover_letter); })
        .catch((err) => { if (!(err instanceof ApiError && err.status === 404)) throw err; });
    }
  }, [match.id, match.has_tailored]);

  async function generate() {
    const t = await gen.run(() => api<Tailored>(`/matches/${match.id}/tailor`, { method: "POST" }));
    if (t) {
      setTailored(t);
      setLetter(t.cover_letter);
      onTailored();
    }
  }

  const facts = profile?.facts;
  const entry = (kind: "experience" | "projects", id: string) =>
    kind === "experience" ? facts?.experience.find((e) => e.id === id) : facts?.projects.find((p) => p.id === id);

  if (!tailored) {
    return (
      <div className="flex flex-col gap-3 rounded-xl bg-zinc-50 p-4 dark:bg-zinc-900">
        <p className="text-sm text-zinc-600 dark:text-zinc-400">
          Create a resume and cover letter for this job. Only facts you confirmed are used; anything else the AI adds is removed.
        </p>
        {gen.error && <Alert tone="error">{gen.error}</Alert>}
        <Button className="w-fit" loading={gen.pending} onClick={generate}>
          {gen.pending ? "Tailoring… (up to a minute)" : "Tailor my resume"}
        </Button>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-5 rounded-xl bg-zinc-50 p-4 dark:bg-zinc-900">
      <div className="flex flex-wrap items-center gap-3">
        <Badge tone="success">{tailored.method === "basic" ? "Reordered for this job" : "Tailored with AI"}</Badge>
        {tailored.stale && <Badge tone="warning">Your profile changed since; regenerate</Badge>}
        <a className="ml-auto text-sm font-medium underline" href={`/api/matches/${match.id}/tailored/pdf`} target="_blank" rel="noreferrer">
          Download PDF
        </a>
        <Button variant="secondary" loading={gen.pending} onClick={generate}>Regenerate</Button>
      </div>
      {gen.error && <Alert tone="error">{gen.error}</Alert>}

      {tailored.issues.length > 0 && (
        <details className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm dark:border-amber-900 dark:bg-amber-950">
          <summary className="cursor-pointer font-medium">
            Kept it truthful: {tailored.issues.length} change{tailored.issues.length === 1 ? "" : "s"} undone
          </summary>
          <ul className="mt-2 list-disc pl-5 text-xs">
            {tailored.issues.map((i, n) => <li key={n}><strong>{i.where}:</strong> {i.problem} → {i.action}</li>)}
          </ul>
        </details>
      )}

      <section className="flex flex-col gap-3 text-sm">
        {tailored.content.summary && <p className="italic">{tailored.content.summary}</p>}
        <p><span className="font-medium">Skills:</span> {tailored.content.skills.join(", ")}</p>
        {(["experience", "projects"] as const).map((kind) =>
          tailored.content[kind].map((item) => {
            const e = entry(kind, item.source_id);
            if (!e) return null;
            const heading = "company" in e ? `${e.title}, ${e.company}` : e.name;
            return (
              <div key={item.source_id}>
                <p className="font-medium">{heading}</p>
                <ul className="list-disc pl-5 text-zinc-700 dark:text-zinc-300">
                  {item.bullets.map((b) => <li key={b.source_id}>{b.text}</li>)}
                </ul>
              </div>
            );
          }),
        )}
      </section>

      <div className="flex flex-col gap-2">
        <label htmlFor={`cl-${match.id}`} className="text-sm font-medium">Cover letter (edit freely; your words are kept as written)</label>
        <textarea
          id={`cl-${match.id}`}
          className="min-h-64 rounded-lg border border-zinc-300 bg-white p-3 text-sm dark:border-zinc-700 dark:bg-zinc-950"
          value={letter}
          onChange={(e) => setLetter(e.target.value)}
        />
        <div className="flex items-center gap-3">
          <Button
            variant="secondary"
            disabled={letter === tailored.cover_letter}
            loading={save.pending}
            onClick={async () => {
              const t = await save.run(
                () => api<Tailored>(`/matches/${match.id}/tailored/cover-letter`, { method: "PUT", json: { cover_letter: letter } }),
                "Saved.",
              );
              if (t) setTailored(t);
            }}
          >
            Save cover letter
          </Button>
          <Button variant="ghost" onClick={() => navigator.clipboard.writeText(letter)}>Copy</Button>
          {save.error && <span className="text-sm text-red-600">{save.error}</span>}
          {save.success && <span className="text-sm text-green-700">{save.success}</span>}
        </div>
      </div>
    </div>
  );
}
