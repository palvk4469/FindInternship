"use client";

import { useEffect, useState } from "react";
import {
  Check,
  Save,
  ShieldAlert,
  Target,
  Zap,
} from "lucide-react";

import { Alert, Button, Card, Input, Select, TagInput, Toggle, useAction } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { JobType, Preferences } from "@/lib/types";

/** Suggestions for the country field; anything else can be typed. */
const COUNTRIES = [
  "Anywhere", "India", "United States", "United Kingdom", "Canada", "Germany", "Netherlands",
  "France", "Ireland", "Switzerland", "Spain", "Poland", "Sweden", "Singapore",
  "United Arab Emirates", "Australia", "Japan", "Israel", "Bangladesh", "Pakistan", "Nepal",
  "Sri Lanka", "Indonesia", "Philippines", "Nigeria", "Kenya",
];

const JOB_TYPES: { value: JobType; label: string }[] = [
  { value: "internship", label: "Internship" },
  { value: "full_time", label: "Full-time" },
  { value: "part_time", label: "Part-time" },
  { value: "contract", label: "Contract / Freelance" },
];

const numberOrNull = (v: string) => (v === "" ? null : Number(v));

export function PreferencesForm({ onSaved }: { onSaved?: () => void }) {
  const { refresh } = useAuth();
  const [prefs, setPrefs] = useState<Preferences | null>(null);
  const save = useAction();

  useEffect(() => {
    void api<Preferences>("/preferences").then(setPrefs);
  }, []);

  if (!prefs) return null;
  const set = (patch: Partial<Preferences>) => setPrefs({ ...prefs, ...patch });

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const saved = await save.run(() => api<Preferences>("/preferences", { method: "PUT", json: prefs }), "Preferences saved successfully.");
    if (saved) {
      setPrefs(saved);
      await refresh();
      onSaved?.();
    }
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-6">
      {/* Target Criteria */}
      <Card
        title="Targeting &amp; Eligibility"
        description="The roles, places and experience FindIntern matches you against."
        icon={<Target className="size-5 text-zinc-500" />}
      >
        <div className="flex flex-col gap-4">
          <TagInput
            label="Target Roles"
            values={prefs.roles}
            onChange={(roles) => set({ roles })}
            placeholder="Backend Developer, SDE Intern, Data Analyst…"
            hint="Press Enter after each role title."
          />

          <TagInput
            label="Keywords / Tech Stack"
            values={prefs.keywords}
            onChange={(keywords) => set({ keywords })}
            placeholder="python, react, postgresql…"
            hint="Optional. Listings that mention these score higher."
          />

          <div className="flex flex-col gap-2 rounded-xl border border-separator bg-fill p-4">
            <span className="text-xs font-semibold text-zinc-700 dark:text-zinc-300">Job Types</span>
            <div className="flex flex-wrap gap-4 pt-1">
              {JOB_TYPES.map((t) => (
                <Toggle
                  key={t.value}
                  label={t.label}
                  checked={prefs.job_types.includes(t.value)}
                  onChange={(on) =>
                    set({
                      job_types: on
                        ? [...prefs.job_types, t.value]
                        : prefs.job_types.filter((x) => x !== t.value),
                    })
                  }
                />
              ))}
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <div className="sm:col-span-2">
              <TagInput
                label="Preferred Cities"
                values={prefs.locations}
                onChange={(locations) => set({ locations })}
                placeholder="Bengaluru, London, Berlin…"
                hint="Leave empty to consider every city in the countries you can work in."
              />
            </div>
            <div className="flex flex-col gap-2">
              <Input
                label="Where you can work"
                list="work-countries"
                value={prefs.country}
                onChange={(e) => set({ country: e.target.value })}
                placeholder="India"
                hint="One or more countries, e.g. “India, Singapore”. Choose Anywhere if you can relocate."
              />
              <datalist id="work-countries">
                {COUNTRIES.map((c) => (
                  <option key={c} value={c} />
                ))}
              </datalist>
              <div className="flex flex-wrap gap-1.5">
                {["Anywhere", "India", "United States", "United Kingdom", "Germany", "Singapore"].map((c) => (
                  <button
                    key={c}
                    type="button"
                    onClick={() => set({ country: c })}
                    className={`pressable rounded-full border px-2.5 py-1 text-xs font-medium ${prefs.country === c ? "border-tint bg-tint text-white" : "border-separator text-label-2 hover:bg-fill"}`}
                  >
                    {c}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <div className="flex flex-wrap gap-6 rounded-xl border border-separator bg-fill p-4">
            <Toggle label="Remote opportunities" checked={prefs.remote_ok} onChange={(remote_ok) => set({ remote_ok })} />
            <Toggle label="On-site / Hybrid" checked={prefs.onsite_ok} onChange={(onsite_ok) => set({ onsite_ok })} />
            <Toggle label="Paid listings only" checked={prefs.paid_only} onChange={(paid_only) => set({ paid_only })} hint="Filter out unpaid positions" />
          </div>

          <div className="grid gap-4 sm:grid-cols-3 lg:grid-cols-5">
            <Input
              label="Minimum pay (₹/month)"
              hint={
                prefs.job_types.includes("full_time")
                  ? `For full-time jobs this is the salary per month: ₹50,000 is 6 LPA${
                      prefs.min_stipend ? `, so yours is ${(prefs.min_stipend * 12 / 100000).toFixed(1)} LPA` : ""
                    }`
                  : "Applies to listings that state pay in rupees"
              }
              type="number"
              min={0}
              placeholder="15000"
              value={prefs.min_stipend ?? ""}
              onChange={(e) => set({ min_stipend: numberOrNull(e.target.value) })}
            />
            <Input
              label="Work experience (years)"
              type="number"
              min={0}
              max={50}
              placeholder="0"
              value={prefs.experience_years ?? ""}
              onChange={(e) => set({ experience_years: numberOrNull(e.target.value) })}
              hint="From your resume. Jobs asking for much more are hidden."
            />
            <Input
              label="Graduation Year"
              type="number"
              min={2000}
              max={2100}
              placeholder="2026"
              value={prefs.graduation_year ?? ""}
              onChange={(e) => set({ graduation_year: numberOrNull(e.target.value) })}
              hint="Hides listings for other batches."
            />
            {prefs.job_types.includes("internship") && (
              <Input
                label="Max Duration (months)"
                type="number"
                min={1}
                max={24}
                placeholder="6"
                value={prefs.max_duration_months ?? ""}
                onChange={(e) => set({ max_duration_months: numberOrNull(e.target.value) })}
              />
            )}
            <Input
              label="Available From"
              type="date"
              value={prefs.available_from ?? ""}
              onChange={(e) => set({ available_from: e.target.value || null })}
            />
          </div>
        </div>
      </Card>

      {/* Avoidance & Negative Constraints */}
      <Card
        title="Companies and keywords to skip"
        description="Filter out companies, industries, or keywords you want to avoid."
        icon={<ShieldAlert className="size-5 text-amber-500" />}
      >
        <div className="flex flex-col gap-4">
          <TagInput
            label="Companies to Skip"
            values={prefs.excluded_companies}
            onChange={(excluded_companies) => set({ excluded_companies })}
            placeholder="Acme Corp, OldCompany…"
            hint="Companies you have already interviewed with or wish to ignore."
          />
          <TagInput
            label="Keywords to Skip"
            values={prefs.excluded_keywords}
            onChange={(excluded_keywords) => set({ excluded_keywords })}
            placeholder="sales, telecalling, unpaid, commission…"
          />
        </div>
      </Card>

      {/* Safety & Dispatch Rules */}
      <Card
        title="How applications are sent"
        description="Choose how cautious FindIntern should be. In review mode, nothing is sent until you approve it."
        icon={<Zap className="size-5 text-indigo-500" />}
      >
        <div className="flex flex-col gap-4">
          <Select
            label="Mode"
            value={prefs.mode}
            onChange={(e) => set({ mode: e.target.value as Preferences["mode"] })}
          >
            <option value="review">Review mode: I approve every application</option>
            <option value="auto_high_confidence">Auto mode: send my strongest matches for me, and hand me the rest</option>
          </Select>

          <div className="grid gap-4 sm:grid-cols-2">
            <Input
              label="Minimum match score threshold"
              type="number"
              min={0}
              max={100}
              value={prefs.score_threshold}
              onChange={(e) => set({ score_threshold: Number(e.target.value) })}
              hint="Listings below this score are hidden. Matches scored by keywords alone use a lower cut-off, 70% of this."
            />
            <Input
              label="Auto-apply score threshold"
              type="number"
              min={0}
              max={100}
              value={prefs.auto_submit_score}
              disabled={prefs.mode === "review"}
              onChange={(e) => set({ auto_submit_score: Number(e.target.value) })}
              hint="Auto mode only sends jobs the AI scored at or above this."
            />
            <Input
              label="Maximum applications per day"
              type="number"
              min={1}
              max={50}
              value={prefs.daily_cap}
              onChange={(e) => set({ daily_cap: Number(e.target.value) })}
              hint="Daily submission ceiling."
            />
            <Input
              label="Maximum per job site per day"
              type="number"
              min={1}
              max={50}
              value={prefs.per_source_daily_cap}
              onChange={(e) => set({ per_source_daily_cap: Number(e.target.value) })}
            />
            <Input
              label="Company re-application cooldown (days)"
              type="number"
              min={0}
              max={365}
              value={prefs.company_cooldown_days}
              onChange={(e) => set({ company_cooldown_days: Number(e.target.value) })}
              hint="Prevents multiple applications to the same employer within this window."
            />
          </div>

          <div className="rounded-xl border border-separator bg-fill p-4">
            <Toggle
              label="Pause applying"
              hint="Stops automatic and scheduled applications. Your preferences are kept."
              checked={prefs.paused}
              onChange={(paused) => set({ paused })}
            />
          </div>
        </div>
      </Card>

      {save.error && <Alert tone="error">{save.error}</Alert>}
      {save.success && (
        <Alert tone="success">
          <div className="flex items-center gap-1.5">
            <Check className="size-4" />
            <span>{save.success}</span>
          </div>
        </Alert>
      )}

      <div className="pt-2">
        <Button
          type="submit"
          className="w-fit"
          loading={save.pending}
          disabled={!prefs.roles.length || !prefs.job_types.length}
          icon={<Save className="size-4" />}
        >
          Save preferences
        </Button>
      </div>
    </form>
  );
}
