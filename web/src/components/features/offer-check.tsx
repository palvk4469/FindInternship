"use client";

import { useState } from "react";
import { AlertTriangle, ShieldAlert, ShieldQuestion } from "lucide-react";

import { Alert, Badge, Button, Textarea, useAction } from "@/components/ui";
import { api } from "@/lib/api";

type Finding = { id: string; level: "high" | "medium" | "low"; title: string; why: string };
type Result = {
  verdict: "risky" | "concerns" | "none" | "too_short";
  headline: string;
  findings: Finding[];
  next_steps: string[];
};

const LEVEL: Record<Finding["level"], { label: string; tone: "error" | "warning" | "neutral" }> = {
  high: { label: "Serious", tone: "error" },
  medium: { label: "Be careful", tone: "warning" },
  low: { label: "Worth knowing", tone: "neutral" },
};

const BANNER: Record<Result["verdict"], string> = {
  risky: "border-red-300 bg-red-50 text-red-900 dark:border-red-900 dark:bg-red-950/40 dark:text-red-200",
  concerns: "border-amber-300 bg-amber-50 text-amber-900 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-200",
  none: "border-zinc-200 bg-zinc-50 text-zinc-800 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-200",
  too_short: "border-zinc-200 bg-zinc-50 text-zinc-800 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-200",
};

export function OfferCheck() {
  const [text, setText] = useState("");
  const [result, setResult] = useState<Result | null>(null);
  const check = useAction();

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setResult(null);
    const res = await check.run(() => api<Result>("/check", { json: { text } }));
    if (res) setResult(res);
  }

  const Icon = result?.verdict === "risky" ? ShieldAlert : result?.verdict === "concerns" ? AlertTriangle : ShieldQuestion;

  return (
    <div className="flex flex-col gap-6">
      <form onSubmit={submit} className="flex flex-col gap-3">
        <Textarea
          label="Paste the offer, message or listing"
          rows={8}
          maxLength={12000}
          required
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Congratulations! You have been selected for an internship. To confirm, pay a registration fee of ₹1,500…"
          hint="We don't open links and we don't keep what you paste. Don't include your own passwords or ID numbers."
        />
        <div>
          <Button type="submit" loading={check.pending}>Check it</Button>
        </div>
      </form>

      {check.error && <Alert tone="error">{check.error}</Alert>}

      {result && (
        <div className="flex flex-col gap-5" aria-live="polite">
          <div className={`flex gap-3 rounded-2xl border p-4 ${BANNER[result.verdict]}`}>
            <Icon className="mt-0.5 size-5 shrink-0" />
            <p className="font-medium leading-relaxed">{result.headline}</p>
          </div>

          {result.findings.length > 0 && (
            <ul className="flex flex-col gap-3">
              {result.findings.map((f) => (
                <li key={f.id} className="rounded-xl border border-zinc-200 p-4 dark:border-zinc-800">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone={LEVEL[f.level].tone}>{LEVEL[f.level].label}</Badge>
                    <h2 className="font-semibold text-zinc-900 dark:text-white">{f.title}</h2>
                  </div>
                  <p className="mt-1.5 text-sm leading-relaxed text-zinc-600 dark:text-zinc-400">{f.why}</p>
                </li>
              ))}
            </ul>
          )}

          {result.next_steps.length > 0 && (
            <div>
              <h2 className="font-semibold text-zinc-900 dark:text-white">What to do</h2>
              <ol className="mt-2 list-decimal space-y-2 pl-5 text-sm leading-relaxed text-zinc-700 dark:text-zinc-300">
                {result.next_steps.map((s) => <li key={s}>{s}</li>)}
              </ol>
              <p className="mt-4 text-sm text-zinc-600 dark:text-zinc-400">
                Report online fraud at{" "}
                <a href="https://cybercrime.gov.in" target="_blank" rel="noreferrer" className="underline hover:text-zinc-900 dark:hover:text-white">
                  cybercrime.gov.in
                </a>{" "}
                or call <strong>1930</strong>.
              </p>
            </div>
          )}
        </div>
      )}

      <p className="text-xs leading-relaxed text-zinc-500 dark:text-zinc-400">
        This checks the wording against common scam patterns. It can miss scams and it can raise false alarms, so it
        is a prompt to check, not a ruling about any company.
      </p>
    </div>
  );
}
