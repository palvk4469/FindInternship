"use client";

import { useEffect, useState } from "react";
import { Check, Save, User } from "lucide-react";

import { Alert, Button, Card, Input, useAction } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Profile } from "@/lib/types";

/** Links are usually written without a scheme: "github.com/asha". */
const withScheme = (url: string) => {
  const trimmed = url.trim();
  return !trimmed || /^https?:\/\//i.test(trimmed) ? trimmed : `https://${trimmed}`;
};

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
    const links = {
      ...body.links,
      linkedin: withScheme(body.links.linkedin),
      github: withScheme(body.links.github),
      portfolio: withScheme(body.links.portfolio),
    };
    const saved = await save.run(
      () => api<Profile>("/profile", { method: "PUT", json: { ...body, links } }),
      "Profile details saved.",
    );
    if (saved) {
      setProfile(saved);
      await refresh();
      onSaved?.();
    }
  }

  return (
    <Card
      title="Candidate Contact & Links"
      description="Used for pre-filling application forms and email signatures. Recruiters see these contact details."
      icon={<User className="size-5 text-zinc-500" />}
    >
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <Input
          label="Full name"
          required
          placeholder="Asha Verma"
          value={profile.full_name}
          onChange={(e) => set("full_name", e.target.value)}
        />
        <Input
          label="Phone number"
          type="tel"
          value={profile.phone}
          onChange={(e) => set("phone", e.target.value)}
          placeholder="+91 98765 43210"
        />
        <Input
          label="Current City"
          value={profile.location}
          onChange={(e) => set("location", e.target.value)}
          placeholder="Bengaluru, India"
        />
        <Input
          label="Expected stipend (₹ / month)"
          type="number"
          min={0}
          value={profile.expected_stipend ?? ""}
          onChange={(e) => set("expected_stipend", e.target.value === "" ? null : Number(e.target.value))}
          placeholder="25000"
          hint="Leave blank if you prefer to decide per opportunity."
        />
        <Input
          label="LinkedIn profile"
          inputMode="url"
          value={profile.links.linkedin}
          onChange={(e) => setLink("linkedin", e.target.value)}
          placeholder="https://linkedin.com/in/username"
        />
        <Input
          label="GitHub profile"
          inputMode="url"
          value={profile.links.github}
          onChange={(e) => setLink("github", e.target.value)}
          placeholder="https://github.com/username"
        />
        <Input
          label="Portfolio / Website"
          inputMode="url"
          value={profile.links.portfolio}
          onChange={(e) => setLink("portfolio", e.target.value)}
          placeholder="https://yourname.dev"
        />
        <Input
          label="Availability window"
          value={profile.availability}
          onChange={(e) => set("availability", e.target.value)}
          placeholder="Immediately, 6 months full-time"
        />
        <Input
          label="Work authorization"
          className="sm:col-span-2"
          value={profile.work_authorization}
          onChange={(e) => set("work_authorization", e.target.value)}
          placeholder="Indian citizen (authorized to work full-time)"
          hint="Used for work authorization questions on application forms. Leave blank if unsure."
        />
        <div className="flex items-center gap-3 sm:col-span-2 border-t border-zinc-100 pt-4 dark:border-zinc-800">
          <Button type="submit" loading={save.pending} icon={<Save className="size-4" />}>
            Save details
          </Button>
          {save.error && <span className="text-xs text-red-500">{save.error}</span>}
          {save.success && (
            <span className="inline-flex items-center gap-1 text-xs text-emerald-600 dark:text-emerald-400">
              <Check className="size-3.5" /> {save.success}
            </span>
          )}
        </div>
      </form>
    </Card>
  );
}
