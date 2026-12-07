"use client";

import { useEffect, useState } from "react";
import { Sparkles } from "lucide-react";

import { AtsCard } from "@/components/features/ats-card";
import { ByoAiBanner } from "@/components/features/byo-ai-banner";
import { ResumeDiffViewer } from "@/components/features/resume-diff-viewer";
import { Alert, Button, useAction } from "@/components/ui";
import { ApiError, api } from "@/lib/api";
import type { Match, Profile, Tailored } from "@/lib/types";

/** Shows the tailored resume next to the confirmed facts, and the editable cover letter. */
export function TailorPanel({ match, onTailored }: { match: Match; onTailored: () => void }) {
  const [tailored, setTailored] = useState<Tailored | null>(null);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [version, setVersion] = useState(0); // a regenerated resume starts with a fresh editor
  const gen = useAction();

  useEffect(() => {
    void api<Profile>("/profile").then(setProfile);
    if (match.has_tailored) {
      void api<Tailored>(`/matches/${match.id}/tailored`)
        .then((t) => setTailored(t))
        .catch((err) => {
          if (!(err instanceof ApiError && err.status === 404)) throw err;
        });
    }
  }, [match.id, match.has_tailored]);

  async function generate() {
    const t = await gen.run(() => api<Tailored>(`/matches/${match.id}/tailor`, { method: "POST" }));
    if (t) {
      setTailored(t);
      setVersion((v) => v + 1);
      onTailored();
    }
  }

  if (!tailored) {
    return (
      <div className="flex flex-col gap-3 rounded-2xl border border-separator bg-fill p-5">
        <div className="flex items-start gap-3">
          <div className="flex size-9 shrink-0 items-center justify-center rounded-xl bg-indigo-500/10 text-indigo-600 dark:text-indigo-400">
            <Sparkles className="size-4" />
          </div>
          <div>
            <h4 className="text-sm font-semibold text-zinc-900 dark:text-white">Resume and cover letter for this job</h4>
            <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400 leading-relaxed">
              Built for {match.job.company} from the facts you confirmed. Names, titles, dates and grades come straight from
              your profile, and any numbers, tools or skills the AI adds are undone. You&apos;ll see what changed.
            </p>
          </div>
        </div>
        {gen.error && <Alert tone="error">{gen.error}</Alert>}
        <div className="pt-2">
          <Button loading={gen.pending} onClick={generate} icon={<Sparkles className="size-4" />}>
            {gen.pending ? "Tailoring resume… (up to a minute)" : "Tailor resume for this job"}
          </Button>
        </div>
      </div>
    );
  }

  const quotaIssue = tailored?.issues.some((i) => i.where === "ai" && /quota|API key|2 minutes/i.test(i.problem));

  return (
    <div className="flex flex-col gap-3">
      {gen.error && <Alert tone="error">{gen.error}</Alert>}
      {quotaIssue && <ByoAiBanner compact />}
      {tailored.ats && !tailored.stale && <AtsCard report={tailored.ats} />}
      <ResumeDiffViewer
        key={version}
        match={match}
        profile={profile}
        tailored={tailored}
        onRegenerate={generate}
        onSaved={setTailored}
        generating={gen.pending}
      />
    </div>
  );
}
