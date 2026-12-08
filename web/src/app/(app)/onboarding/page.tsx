"use client";

import { useEffect, useRef, useState } from "react";
import { ArrowRight, Check } from "lucide-react";

import { AISettings } from "@/components/features/integrations";
import { QuickReview } from "@/components/features/quick-review";
import { ResumeManager } from "@/components/features/resume-manager";
import { TryImport } from "@/components/features/try-it";
import { Button } from "@/components/ui";
import { useAuth } from "@/lib/auth";

const STEPS = ["Upload your resume", "Check and see matches"] as const;

/** Two steps to the first matches. Confirming facts, email and the rest are asked for where
 *  they are needed (the first application) and stay on the dashboard checklist. */
export default function OnboardingPage() {
  const { user, refresh } = useAuth();
  const [step, setStep] = useState(0);
  const hadPreferences = useRef<boolean | null>(null);

  // Move on by itself once a resume has filled in what the student wants.
  const ready = !!user && (user.onboarding.preferences || user.onboarding.resumes);
  useEffect(() => {
    if (!user) return;
    if (hadPreferences.current === null) {
      hadPreferences.current = user.onboarding.preferences;
      return;
    }
    if (!hadPreferences.current && user.onboarding.preferences) {
      hadPreferences.current = true;
      setStep(1);
    }
  }, [user]);

  if (!user) return null;

  return (
    <div className="mx-auto flex w-full max-w-2xl flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-label sm:text-3xl">
          {step === 0 ? "Start with your resume" : "One quick check"}
        </h1>
        <p className="mt-1.5 text-sm text-label-2">
          {step === 0
            ? "Drop in your resume. FindIntern reads it and finds internships and fresher jobs that fit, usually in under a minute."
            : "Then we'll check every open listing against your resume."}
        </p>
      </div>

      <ol className="flex items-center gap-3 text-xs font-medium" aria-label="Progress">
        {STEPS.map((label, i) => {
          const done = i < step;
          const current = i === step;
          return (
            <li key={label} className="flex items-center gap-2">
              {i > 0 && <span aria-hidden className="h-px w-6 bg-separator" />}
              <button
                type="button"
                disabled={i === 1 && !ready}
                onClick={() => setStep(i)}
                aria-current={current ? "step" : undefined}
                className={`flex items-center gap-1.5 disabled:opacity-50 ${current ? "text-label" : "text-label-3"}`}
              >
                <span
                  className={`flex size-5 items-center justify-center rounded-full text-[11px] ${
                    done ? "bg-emerald-500 text-white" : current ? "bg-tint text-white" : "bg-fill-strong"
                  }`}
                >
                  {done ? <Check className="size-3" /> : i + 1}
                </span>
                {label}
              </button>
            </li>
          );
        })}
      </ol>

      {step === 0 ? (
        <div className="flex flex-col gap-5">
          <TryImport onImported={() => void refresh().then(() => setStep(1))} />
          <ResumeManager />
          {!user.onboarding.llm && <AISettings />}
          {ready && (
            <Button className="self-end" onClick={() => setStep(1)} icon={<ArrowRight className="size-4" />}>
              Continue
            </Button>
          )}
        </div>
      ) : (
        <QuickReview />
      )}
    </div>
  );
}
