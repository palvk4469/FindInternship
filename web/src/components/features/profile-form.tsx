"use client";

import { useEffect, useState } from "react";

import { Alert, Button, Card, Input, useAction } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Profile } from "@/lib/types";

export function ProfileForm({ onSaved }: { onSaved?: () => void }) {
  const { refresh } = useAuth();
  const [profile, setProfile] = useState<Profile | null>(null);
  const load = useAction();
  const save = useAction();

  useEffect(() => {
    void load.run(() => api<Profile>("/profile")).then((p) => p && setProfile(p));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (!profile) return load.error ? <Alert tone="error">{load.error}</Alert> : null;

  const set = <K extends keyof Profile>(key: K, value: Profile[K]) => setProfile({ ...profile, [key]: value });
  const setLink = (key: "linkedin" | "github" | "portfolio", value: string) =>
    setProfile({ ...profile, links: { ...profile.links, [key]: value } });

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!profile) return;
    const { facts: _facts, facts_confirmed_at: _confirmed, ...body } = profile;
    void _facts;
    void _confirmed;
    const saved = await save.run(() => api<Profile>("/profile", { method: "PUT", json: body }), "Saved.");
    if (saved) {
      setProfile(saved);
      await refresh();
      onSaved?.();
    }
  }

  return (
    <Card title="Your details" description="Used to fill in application forms. Recruiters see this.">
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <Input label="Full name" required value={profile.full_name} onChange={(e) => set("full_name", e.target.value)} />
        <Input label="Phone" type="tel" value={profile.phone} onChange={(e) => set("phone", e.target.value)} placeholder="+91 98765 43210" />
        <Input label="City" value={profile.location} onChange={(e) => set("location", e.target.value)} placeholder="Pune, India" />
        <Input
          label="Expected stipend (₹ / month)"
          type="number"
          min={0}
          value={profile.expected_stipend ?? ""}
          onChange={(e) => set("expected_stipend", e.target.value === "" ? null : Number(e.target.value))}
          hint="Used to answer stipend questions. Leave blank to decide each time."
        />
        <Input label="LinkedIn" type="url" value={profile.links.linkedin} onChange={(e) => setLink("linkedin", e.target.value)} placeholder="https://linkedin.com/in/…" />
        <Input label="GitHub" type="url" value={profile.links.github} onChange={(e) => setLink("github", e.target.value)} placeholder="https://github.com/…" />
        <Input label="Portfolio" type="url" value={profile.links.portfolio} onChange={(e) => setLink("portfolio", e.target.value)} />
        <Input label="Availability" value={profile.availability} onChange={(e) => set("availability", e.target.value)} placeholder="From May 2026, 6 months" />
        <Input
          label="Work authorization"
          className="sm:col-span-2"
          value={profile.work_authorization}
          onChange={(e) => set("work_authorization", e.target.value)}
          placeholder="Indian citizen"
          hint="Some forms ask this. Leave blank if unsure; FindIntern will ask you instead of guessing."
        />
        <div className="flex items-center gap-3 sm:col-span-2">
          <Button type="submit" loading={save.pending}>Save details</Button>
          {save.error && <span className="text-sm text-red-600">{save.error}</span>}
          {save.success && <span className="text-sm text-green-700">{save.success}</span>}
        </div>
      </form>
    </Card>
  );
}
