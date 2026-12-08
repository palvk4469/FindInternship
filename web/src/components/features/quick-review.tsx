"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { ArrowRight } from "lucide-react";

import { Alert, Button, Card, Input, Skeleton, TagInput, Toggle, useAction } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { EXPERIENCED_FROM } from "@/lib/format";
import type { JobType, Preferences, Profile } from "@/lib/types";

const JOB_TYPES: { value: JobType; label: string }[] = [
  { value: "internship", label: "Internship" },
  { value: "full_time", label: "Full-time" },
  { value: "part_time", label: "Part-time" },
];
const SKILLS_SHOWN = 14;

/** The one check before the first matches: what the resume says they want. Everything else
 *  (facts, pay, email) is asked for where it is needed. */
export function QuickReview() {
  const router = useRouter();
  const { refresh } = useAuth();
  const [profile, setProfile] = useState<Profile | null>(null);
  const [prefs, setPrefs] = useState<Preferences | null>(null);
  const save = useAction();

  useEffect(() => {
    void Promise.all([api<Profile>("/profile"), api<Preferences>("/preferences")]).then(([p, q]) => {
      setProfile(p);
      setPrefs(q);
    });
  }, []);

  if (!profile || !prefs) return <Skeleton className="h-80" />;
  const set = (patch: Partial<Preferences>) => setPrefs({ ...prefs, ...patch });
  const toggleType = (value: JobType) =>
    set({
      job_types: prefs.job_types.includes(value)
        ? prefs.job_types.filter((t) => t !== value)
        : [...prefs.job_types, value],
    });
  const years = prefs.experience_years ?? 0;
  const experienced = years >= EXPERIENCED_FROM;
  // Crossing into "experienced" drops internships, the way the resume would have.
  const setYears = (value: number | null) =>
    set({
      experience_years: value,
      ...((value ?? 0) >= EXPERIENCED_FROM && prefs.job_types.includes("internship")
        ? { job_types: prefs.job_types.filter((t) => t !== "internship").concat(prefs.job_types.includes("full_time") ? [] : ["full_time"]) }
        : {}),
    });
  const skills = profile.facts.skills ?? [];
  const ready = prefs.roles.length > 0 && prefs.job_types.length > 0;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const saved = await save.run(() => api<Preferences>("/preferences", { method: "PUT", json: prefs }));
    if (saved) {
      await refresh();
      router.push("/matches?finding=1");
    }
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-5">
      <Card
        title={profile.full_name ? `Looks right, ${profile.full_name.split(" ")[0]}?` : "Looks right?"}
        description="This is what we read from your resume. Fix anything that's off, then see your matches."
      >
        <div className="flex flex-col gap-5">
          <TagInput
            label="Roles you want"
            values={prefs.roles}
            onChange={(roles) => set({ roles })}
            placeholder="Backend Developer, Data Analyst…"
            hint="Press Enter after each one."
          />

          <fieldset className="flex flex-col gap-2">
            <legend className="mb-2 pl-1 text-[13px] font-medium text-label-2">Looking for</legend>
            <div className="flex flex-wrap gap-2">
              {JOB_TYPES.map(({ value, label }) => {
                const on = prefs.job_types.includes(value);
                return (
                  <button
                    key={value}
                    type="button"
                    aria-pressed={on}
                    onClick={() => toggleType(value)}
                    className={`pressable rounded-full px-4 py-2 text-sm font-medium transition ${
                      on ? "bg-tint text-white" : "bg-fill text-label-2 hover:bg-fill-strong"
                    }`}
                  >
                    {label}
                  </button>
                );
              })}
            </div>
          </fieldset>

          <div className="grid gap-4 sm:grid-cols-3">
            <Input
              label="Work experience (years)"
              type="number"
              inputMode="numeric"
              min={0}
              max={50}
              value={prefs.experience_years ?? ""}
              onChange={(e) => setYears(e.target.value === "" ? null : Number(e.target.value))}
              hint={experienced ? "Shows roles at your level." : "Internships don't count. 0 is fine."}
            />
            {!experienced && (
              <Input
                label="Graduation year"
                type="number"
                inputMode="numeric"
                min={2000}
                max={2100}
                value={prefs.graduation_year ?? ""}
                onChange={(e) => set({ graduation_year: e.target.value === "" ? null : Number(e.target.value) })}
                hint="Hides listings meant for other batches."
              />
            )}
            <TagInput
              label="Cities"
              values={prefs.locations}
              onChange={(locations) => set({ locations })}
              placeholder="Bengaluru, Pune…"
              hint="Leave empty for anywhere."
            />
          </div>
          <Toggle
            label="Remote is fine"
            checked={prefs.remote_ok}
            onChange={(remote_ok) => set({ remote_ok })}
          />

          {skills.length > 0 && (
            <div>
              <p className="mb-2 pl-1 text-[13px] font-medium text-label-2">Skills we found</p>
              <ul className="flex flex-wrap gap-1.5">
                {skills.slice(0, SKILLS_SHOWN).map((s) => (
                  <li key={s} className="rounded-full bg-fill px-2.5 py-1 text-xs text-label-2">
                    {s}
                  </li>
                ))}
                {skills.length > SKILLS_SHOWN && (
                  <li className="px-1 py-1 text-xs text-label-3">+{skills.length - SKILLS_SHOWN} more</li>
                )}
              </ul>
              <p className="mt-2 pl-1 text-xs text-label-3">
                You&apos;ll check every detail of your resume before your first application.
              </p>
            </div>
          )}
        </div>
      </Card>

      {save.error && <Alert tone="error">{save.error}</Alert>}

      <Link href="/preferences" className="pl-1 text-xs text-label-3 hover:text-label">
        More filters: pay, duration, auto-apply
      </Link>

      {/* Stays in reach above the phone tab bar while the form scrolls. */}
      <div className="sticky bottom-[calc(max(12px,env(safe-area-inset-bottom))+4.75rem)] z-10 lg:bottom-4">
        <Button
          type="submit"
          size="lg"
          disabled={!ready}
          loading={save.pending}
          icon={<ArrowRight className="size-4" />}
          className="w-full shadow-lg sm:w-auto"
        >
          Show my matches
        </Button>
      </div>
    </form>
  );
}
