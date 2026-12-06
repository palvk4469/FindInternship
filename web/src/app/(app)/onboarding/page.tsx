"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { ArrowLeft, ArrowRight, Check } from "lucide-react";

import { FactsEditor } from "@/components/features/facts-editor";
import { AISettings, EmailSettings } from "@/components/features/integrations";
import { PreferencesForm } from "@/components/features/preferences-form";
import { ProfileForm } from "@/components/features/profile-form";
import { ResumeManager } from "@/components/features/resume-manager";
import { TryImport } from "@/components/features/try-it";
import { Button } from "@/components/ui";
import { useAuth } from "@/lib/auth";

const STEPS = [
  { key: "resumes", label: "Upload Resume" },
  { key: "profile", label: "Check Details" },
  { key: "facts_confirmed", label: "Confirm Facts" },
  { key: "preferences", label: "Check Preferences" },
  { key: "email", label: "Connect Email" },
] as const;

export default function OnboardingPage() {
  const router = useRouter();
  const { user, refresh } = useAuth();
  const [step, setStep] = useState(0);
  const [factsVersion, setFactsVersion] = useState(0);

  if (!user) return null;
  const o = user.onboarding;
  const canContinue = [
    o.resumes || o.facts_confirmed,
    o.profile,
    o.facts_confirmed,
    o.preferences,
    true,
  ][step];

  const next = () => (step < STEPS.length - 1 ? setStep(step + 1) : router.push("/dashboard"));

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-zinc-900 dark:text-white">
          Onboarding Setup
        </h1>
        <p className="mt-1 text-sm text-zinc-500">
          Upload your resume and FindIntern fills in the rest. You only check it and add what a resume can&apos;t tell us.
        </p>
      </div>

      {/* Stepper Navigation */}
      <ol className="flex flex-wrap gap-2 text-xs">
        {STEPS.map((s, i) => {
          const isDone = user.onboarding[s.key as keyof typeof user.onboarding];
          const isCurrent = i === step;
          return (
            <li key={s.label}>
              <button
                onClick={() => setStep(i)}
                className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 font-medium transition ${
                  isCurrent
                    ? "bg-zinc-900 text-white shadow-xs dark:bg-white dark:text-zinc-900"
                    : "bg-zinc-100 text-zinc-600 hover:bg-zinc-200/70 dark:bg-zinc-800 dark:text-zinc-400"
                }`}
              >
                <span
                  className={`flex size-4 items-center justify-center rounded-full text-[10px] font-bold ${
                    isDone
                      ? isCurrent
                        ? "bg-white/20 text-white dark:bg-zinc-900/20 dark:text-zinc-900"
                        : "bg-emerald-500 text-white"
                      : "opacity-60"
                  }`}
                >
                  {isDone ? <Check className="size-2.5" /> : i + 1}
                </span>
                <span>{s.label}</span>
              </button>
            </li>
          );
        })}
      </ol>

      {/* Active Step Content */}
      <div className="min-h-[400px]">
        {step === 0 && (
          <div className="flex flex-col gap-6">
            <TryImport
              onImported={() => {
                setFactsVersion((v) => v + 1);
                void refresh().then(() => setStep(1));
              }}
            />
            <ResumeManager onChange={() => setFactsVersion((v) => v + 1)} />
            {!o.llm && <AISettings />}
          </div>
        )}
        {step === 1 && <ProfileForm onSaved={next} />}
        {step === 2 && <FactsEditor reloadKey={factsVersion} onConfirmed={next} />}
        {step === 3 && <PreferencesForm onSaved={next} />}
        {step === 4 && <EmailSettings />}
      </div>

      {/* Bottom Step Actions */}
      <div className="flex items-center justify-between border-t border-zinc-100 pt-4 dark:border-zinc-800">
        <Button
          variant="ghost"
          size="sm"
          disabled={step === 0}
          onClick={() => setStep(step - 1)}
          icon={<ArrowLeft className="size-3.5" />}
        >
          Previous step
        </Button>
        <div className="flex items-center gap-3">
          {step === 4 && !o.email && (
            <span className="text-xs text-zinc-400">
              You can connect your email later from Settings.
            </span>
          )}
          <Button
            size="sm"
            variant={canContinue ? "primary" : "secondary"}
            onClick={next}
            icon={step < STEPS.length - 1 ? <ArrowRight className="size-3.5" /> : undefined}
          >
            {step === STEPS.length - 1 ? "Finish and go to Dashboard" : canContinue ? "Continue" : "Skip step"}
          </Button>
        </div>
      </div>
    </div>
  );
}
