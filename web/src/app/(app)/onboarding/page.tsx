"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { FactsEditor } from "@/components/features/facts-editor";
import { AISettings, EmailSettings } from "@/components/features/integrations";
import { PreferencesForm } from "@/components/features/preferences-form";
import { ProfileForm } from "@/components/features/profile-form";
import { ResumeManager } from "@/components/features/resume-manager";
import { Button } from "@/components/ui";
import { useAuth } from "@/lib/auth";

const STEPS = ["Details", "Resumes", "Review facts", "Preferences", "Email & AI"] as const;

export default function OnboardingPage() {
  const router = useRouter();
  const { user } = useAuth();
  const [step, setStep] = useState(0);
  const [factsVersion, setFactsVersion] = useState(0);
  if (!user) return null;
  const o = user.onboarding;
  const canContinue = [o.profile, o.resumes || o.facts_confirmed, o.facts_confirmed, o.preferences, true][step];
  const next = () => (step < STEPS.length - 1 ? setStep(step + 1) : router.push("/dashboard"));

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-semibold">Let&apos;s set you up</h1>
        <p className="mt-1 text-sm text-zinc-500">About 5 minutes. You can change everything later.</p>
      </div>
      <ol className="flex flex-wrap gap-2 text-sm">
        {STEPS.map((label, i) => (
          <li key={label}>
            <button
              onClick={() => setStep(i)}
              className={`rounded-full px-3 py-1 ${i === step ? "bg-zinc-900 text-white dark:bg-white dark:text-zinc-900" : "bg-zinc-100 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300"}`}
            >
              {i + 1}. {label}
            </button>
          </li>
        ))}
      </ol>

      {step === 0 && <ProfileForm onSaved={next} />}
      {step === 1 && <ResumeManager onChange={() => setFactsVersion((v) => v + 1)} />}
      {step === 2 && <FactsEditor reloadKey={factsVersion} onConfirmed={next} />}
      {step === 3 && <PreferencesForm onSaved={next} />}
      {step === 4 && (
        <>
          <EmailSettings />
          <AISettings />
        </>
      )}

      <div className="flex items-center justify-between">
        <Button variant="ghost" disabled={step === 0} onClick={() => setStep(step - 1)}>Back</Button>
        <div className="flex items-center gap-3">
          {step === 4 && !o.email && <span className="text-sm text-zinc-500">You can connect email later.</span>}
          <Button variant={canContinue ? "primary" : "secondary"} onClick={next}>
            {step === STEPS.length - 1 ? "Finish" : canContinue ? "Continue" : "Skip for now"}
          </Button>
        </div>
      </div>
    </div>
  );
}
