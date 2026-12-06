"use client";

import { useEffect, useState } from "react";
import { ArrowLeft, ExternalLink } from "lucide-react";

import { Alert, Badge, Button, Skeleton } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import type { Profile } from "@/lib/types";

type Summary = { id: string; title: string; for_who: string; summary: string; steps: number };
type Step = {
  id: string;
  title: string;
  why: string;
  skills: string[];
  demand: Record<string, number | null>;
  resources: { title: string; url: string }[];
  project: string;
};
type Path = Summary & { listings_counted: number; steps: Step[] };

const storageKey = (id: string) => `findintern:path:${id}`;

/** Ticks are kept in this browser only. In private mode they simply aren't remembered. */
function readDone(id: string): Set<string> {
  try {
    return new Set(JSON.parse(localStorage.getItem(storageKey(id)) ?? "[]"));
  } catch {
    return new Set();
  }
}

function PathView({ id, onBack }: { id: string; onBack: () => void }) {
  const [path, setPath] = useState<Path | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<Set<string>>(() => readDone(id));
  const [known, setKnown] = useState<Set<string>>(new Set());

  useEffect(() => {
    api<Path>(`/paths/${id}`).then(setPath).catch((err) => setError(errorMessage(err)));
    // Signed-in students also see which skills their confirmed facts already show.
    api<Profile>("/profile")
      .then((p) => {
        const skills = [...p.facts.skills, ...p.facts.projects.flatMap((x) => x.tech)];
        setKnown(new Set(skills.map((s) => s.toLowerCase())));
      })
      .catch(() => undefined);
  }, [id]);

  function toggle(stepId: string) {
    const next = new Set(done);
    if (next.has(stepId)) next.delete(stepId);
    else next.add(stepId);
    setDone(next);
    try {
      localStorage.setItem(storageKey(id), JSON.stringify([...next]));
    } catch {
      /* ignore */
    }
  }

  if (error) return <Alert tone="error">{error}</Alert>;
  if (!path) {
    return (
      <div className="flex flex-col gap-4">
        <Skeleton className="h-24 rounded-2xl" />
        <Skeleton className="h-40 rounded-2xl" />
        <Skeleton className="h-40 rounded-2xl" />
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-6">
      <div>
        <Button variant="ghost" size="sm" onClick={onBack} icon={<ArrowLeft className="size-3.5" />}>All paths</Button>
        <h2 className="mt-2 text-2xl font-semibold text-zinc-900 dark:text-white">{path.title}</h2>
        <p className="mt-1 leading-relaxed text-zinc-600 dark:text-zinc-400">{path.summary}</p>
        <p className="mt-2 text-xs text-zinc-500 dark:text-zinc-400">
          {done.size} of {path.steps.length} steps ticked. Percentages are the share of the {path.listings_counted}{" "}
          technical internships we track that mention the skill. Your ticks stay in this browser.
        </p>
      </div>

      <ol className="flex flex-col gap-4">
        {path.steps.map((s, i) => (
          <li key={s.id} className="rounded-2xl border border-zinc-200 p-5 dark:border-zinc-800">
            <div className="flex items-start gap-3">
              <input
                type="checkbox"
                aria-label={`Mark "${s.title}" as done`}
                checked={done.has(s.id)}
                onChange={() => toggle(s.id)}
                className="mt-1.5 size-4 shrink-0"
              />
              <div className="min-w-0 flex-1">
                <h3 className="font-semibold text-zinc-900 dark:text-white">{i + 1}. {s.title}</h3>
                <p className="mt-1 text-sm leading-relaxed text-zinc-600 dark:text-zinc-400">{s.why}</p>

                {s.skills.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {s.skills.map((skill) => {
                      const pct = s.demand[skill];
                      const have = known.has(skill.toLowerCase());
                      return (
                        <Badge key={skill} tone={have ? "success" : "neutral"}>
                          {skill}
                          {pct !== null && pct !== undefined ? ` · ${pct}% of listings` : ""}
                          {have ? " · on your profile" : ""}
                        </Badge>
                      );
                    })}
                  </div>
                )}

                <ul className="mt-3 flex flex-col gap-1 text-sm">
                  {s.resources.map((r) => (
                    <li key={r.url}>
                      <a href={r.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 underline hover:text-zinc-900 dark:hover:text-white">
                        {r.title} <ExternalLink className="size-3" />
                      </a>
                    </li>
                  ))}
                </ul>
                <p className="mt-3 rounded-xl bg-zinc-50 p-3 text-sm leading-relaxed text-zinc-700 dark:bg-zinc-900 dark:text-zinc-300">
                  <span className="font-medium">Build: </span>{s.project}
                </p>
              </div>
            </div>
          </li>
        ))}
      </ol>
      <p className="text-xs leading-relaxed text-zinc-500 dark:text-zinc-400">
        These paths are our own and open for anyone to improve. For more detail, roadmap.sh has free visual roadmaps.
        Ticking a step doesn&apos;t add anything to your profile: add a skill there yourself once you&apos;ve used it.
      </p>
    </div>
  );
}

export function CareerPaths() {
  const [paths, setPaths] = useState<Summary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [open, setOpen] = useState<string | null>(null);

  useEffect(() => {
    api<Summary[]>("/paths").then(setPaths).catch((err) => setError(errorMessage(err)));
  }, []);

  if (error) return <Alert tone="error">{error}</Alert>;
  if (!paths) {
    return (
      <div className="grid gap-4 sm:grid-cols-2">
        {[1, 2, 3].map((i) => (
          <Skeleton key={i} className="h-36 rounded-2xl" />
        ))}
      </div>
    );
  }
  if (open) return <PathView id={open} onBack={() => setOpen(null)} />;

  return (
    <ul className="grid gap-4 sm:grid-cols-2">
      {paths.map((p) => (
        <li key={p.id} className="flex flex-col rounded-2xl border border-zinc-200 p-5 dark:border-zinc-800">
          <h2 className="text-lg font-semibold text-zinc-900 dark:text-white">{p.title}</h2>
          <p className="mt-2 flex-1 text-sm leading-relaxed text-zinc-600 dark:text-zinc-400">{p.for_who}</p>
          <div className="mt-4 flex items-center justify-between">
            <span className="text-xs text-zinc-500 dark:text-zinc-400">{p.steps} steps</span>
            <Button size="sm" onClick={() => setOpen(p.id)}>See the path</Button>
          </div>
        </li>
      ))}
    </ul>
  );
}
