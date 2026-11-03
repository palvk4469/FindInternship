"use client";

import { useEffect, useState } from "react";

import { Alert, Button, Card, Input, Select, TagInput, Toggle, useAction } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { JobType, Preferences } from "@/lib/types";

const JOB_TYPES: { value: JobType; label: string }[] = [
  { value: "internship", label: "Internship" },
  { value: "full_time", label: "Full-time" },
  { value: "part_time", label: "Part-time" },
  { value: "contract", label: "Contract / freelance" },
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
    const saved = await save.run(() => api<Preferences>("/preferences", { method: "PUT", json: prefs }), "Preferences saved.");
    if (saved) {
      setPrefs(saved);
      await refresh();
      onSaved?.();
    }
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-6">
      <Card title="What you're looking for">
        <div className="flex flex-col gap-4">
          <TagInput label="Roles" values={prefs.roles} onChange={(roles) => set({ roles })} placeholder="Backend Intern, SDE Intern, Data Analyst…" hint="Press Enter after each role." />
          <TagInput label="Must-have keywords" values={prefs.keywords} onChange={(keywords) => set({ keywords })} placeholder="python, react…" hint="Optional. Jobs mentioning these rank higher." />
          <div className="flex flex-col gap-2">
            <span className="text-sm font-medium">Job types</span>
            <div className="flex flex-wrap gap-4">
              {JOB_TYPES.map((t) => (
                <Toggle
                  key={t.value}
                  label={t.label}
                  checked={prefs.job_types.includes(t.value)}
                  onChange={(on) => set({ job_types: on ? [...prefs.job_types, t.value] : prefs.job_types.filter((x) => x !== t.value) })}
                />
              ))}
            </div>
          </div>
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="sm:col-span-2">
              <TagInput label="Preferred cities" values={prefs.locations} onChange={(locations) => set({ locations })} placeholder="Bengaluru, Pune…" hint="Leave empty for anywhere in your country. Remote jobs aren't affected." />
            </div>
            <Input label="Country" value={prefs.country} onChange={(e) => set({ country: e.target.value })} hint="On-site jobs must be here; remote jobs must be open to it." />
          </div>
          <div className="flex flex-wrap gap-6">
            <Toggle label="Remote" checked={prefs.remote_ok} onChange={(remote_ok) => set({ remote_ok })} />
            <Toggle label="On-site / hybrid" checked={prefs.onsite_ok} onChange={(onsite_ok) => set({ onsite_ok })} />
            <Toggle label="Paid only" checked={prefs.paid_only} onChange={(paid_only) => set({ paid_only })} hint="Skip unpaid internships" />
          </div>
          <div className="grid gap-4 sm:grid-cols-3">
            <Input label="Minimum stipend (₹/month)" type="number" min={0} value={prefs.min_stipend ?? ""} onChange={(e) => set({ min_stipend: numberOrNull(e.target.value) })} />
            <Input label="Graduation year" type="number" min={2000} max={2100} value={prefs.graduation_year ?? ""} onChange={(e) => set({ graduation_year: numberOrNull(e.target.value) })} hint="Skips jobs for other batches" />
            <Input label="Max duration (months)" type="number" min={1} max={24} value={prefs.max_duration_months ?? ""} onChange={(e) => set({ max_duration_months: numberOrNull(e.target.value) })} />
            <Input label="Available from" type="date" value={prefs.available_from ?? ""} onChange={(e) => set({ available_from: e.target.value || null })} />
          </div>
        </div>
      </Card>

      <Card title="Avoid">
        <div className="flex flex-col gap-4">
          <TagInput label="Companies to skip" values={prefs.excluded_companies} onChange={(excluded_companies) => set({ excluded_companies })} hint="E.g. places you've already interviewed." />
          <TagInput label="Keywords to skip" values={prefs.excluded_keywords} onChange={(excluded_keywords) => set({ excluded_keywords })} placeholder="sales, telecalling, unpaid…" />
        </div>
      </Card>

      <Card title="How FindIntern applies" description="Start with review mode. You can loosen it once you trust the matches.">
        <div className="flex flex-col gap-4">
          <Select label="Mode" value={prefs.mode} onChange={(e) => set({ mode: e.target.value as Preferences["mode"] })}>
            <option value="review">Review first: I approve every application</option>
            <option value="auto_high_confidence">Auto-apply to strong matches, ask me about the rest</option>
          </Select>
          <div className="grid gap-4 sm:grid-cols-2">
            <Input label="Minimum match score" type="number" min={0} max={100} value={prefs.score_threshold} onChange={(e) => set({ score_threshold: Number(e.target.value) })} hint="Jobs below this are skipped." />
            <Input label="Auto-apply score" type="number" min={0} max={100} value={prefs.auto_submit_score} disabled={prefs.mode === "review"} onChange={(e) => set({ auto_submit_score: Number(e.target.value) })} hint="Only used in auto mode." />
            <Input label="Max applications per day" type="number" min={1} max={50} value={prefs.daily_cap} onChange={(e) => set({ daily_cap: Number(e.target.value) })} />
            <Input label="Max per job site per day" type="number" min={1} max={50} value={prefs.per_source_daily_cap} onChange={(e) => set({ per_source_daily_cap: Number(e.target.value) })} />
            <Input label="Days before re-applying to a company" type="number" min={0} max={365} value={prefs.company_cooldown_days} onChange={(e) => set({ company_cooldown_days: Number(e.target.value) })} hint="0 allows several roles at once." />
          </div>
          <Toggle label="Pause FindIntern" hint="Stops all new applications until you turn this off." checked={prefs.paused} onChange={(paused) => set({ paused })} />
        </div>
      </Card>

      {save.error && <Alert tone="error">{save.error}</Alert>}
      {save.success && <Alert tone="success">{save.success}</Alert>}
      <Button type="submit" className="w-fit" loading={save.pending} disabled={!prefs.roles.length || !prefs.job_types.length}>
        Save preferences
      </Button>
    </form>
  );
}
