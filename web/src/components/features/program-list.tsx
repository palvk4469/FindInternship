"use client";

import { useEffect, useState } from "react";
import { ExternalLink } from "lucide-react";

import { Alert, Badge } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";

type Program = {
  id: string;
  name: string;
  url: string;
  kind: string;
  what: string;
  eligibility: string;
  stipend: string;
  length: string;
  applications: string;
  last_verified: string;
  opening_soon: boolean;
};

const FIELDS: [keyof Program, string][] = [
  ["eligibility", "Who can apply"],
  ["stipend", "Pay"],
  ["length", "Length"],
  ["applications", "Applications"],
];

export function ProgramList() {
  const [data, setData] = useState<{ note: string; programs: Program[] } | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<{ note: string; programs: Program[] }>("/programs")
      .then(setData)
      .catch((err) => setError(errorMessage(err)));
  }, []);

  if (error) return <Alert tone="error">{error}</Alert>;
  if (!data) return null;

  return (
    <div className="flex flex-col gap-5">
      <p className="text-sm leading-relaxed text-zinc-500 dark:text-zinc-400">{data.note}</p>
      <ul className="flex flex-col gap-4">
        {data.programs.map((p) => (
          <li key={p.id} className="rounded-2xl border border-zinc-200 p-5 dark:border-zinc-800">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-lg font-semibold text-zinc-900 dark:text-white">{p.name}</h2>
              <Badge tone="neutral">{p.kind}</Badge>
              {p.opening_soon && <Badge tone="success">Applications open soon</Badge>}
            </div>
            <p className="mt-2 leading-relaxed text-zinc-700 dark:text-zinc-300">{p.what}</p>
            <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-[8rem_1fr]">
              {FIELDS.map(([key, label]) => (
                <div key={key} className="contents">
                  <dt className="font-medium text-zinc-500 dark:text-zinc-400">{label}</dt>
                  <dd className="leading-relaxed text-zinc-800 dark:text-zinc-200">{p[key] as string}</dd>
                </div>
              ))}
            </dl>
            <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-zinc-100 pt-3 text-xs text-zinc-500 dark:border-zinc-800 dark:text-zinc-400">
              <span>Checked on the official site on {p.last_verified}</span>
              <a href={p.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 font-medium underline hover:text-zinc-900 dark:hover:text-white">
                Official page <ExternalLink className="size-3" />
              </a>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
