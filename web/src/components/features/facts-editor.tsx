"use client";

import { useEffect, useState } from "react";

import { Alert, Button, Card, Input, TagInput, Textarea, useAction } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Bullet, Education, Experience, Facts, Profile, Project } from "@/lib/types";

const blankExperience = (): Experience => ({ id: "", company: "", title: "", location: "", start: "", end: "", bullets: [] });
const blankProject = (): Project => ({ id: "", name: "", link: "", tech: [], bullets: [] });
const blankEducation = (): Education => ({ id: "", institution: "", degree: "", field: "", start: "", end: "", grade: "" });

function BulletList({ items, onChange, label }: { items: Bullet[]; onChange: (b: Bullet[]) => void; label: string }) {
  return (
    <div className="flex flex-col gap-2">
      <span className="text-sm font-medium">{label}</span>
      {items.map((b, i) => (
        <div key={b.id || i} className="flex gap-2">
          <input
            className="flex-1 rounded-lg border border-zinc-300 bg-white px-3 py-1.5 text-sm dark:border-zinc-700 dark:bg-zinc-900"
            value={b.text}
            onChange={(e) => onChange(items.map((x, j) => (j === i ? { ...x, text: e.target.value } : x)))}
          />
          <button type="button" aria-label="Remove line" className="px-2 text-zinc-400 hover:text-red-600" onClick={() => onChange(items.filter((_, j) => j !== i))}>×</button>
        </div>
      ))}
      <button type="button" className="w-fit text-sm text-blue-700 hover:underline dark:text-blue-400" onClick={() => onChange([...items, { id: "", text: "" }])}>
        + Add line
      </button>
    </div>
  );
}

function Section<T>({ title, items, onChange, blank, render }: {
  title: string; items: T[]; onChange: (items: T[]) => void; blank: () => T;
  render: (item: T, update: (patch: Partial<T>) => void) => React.ReactNode;
}) {
  return (
    <div className="flex flex-col gap-3">
      <h3 className="font-medium">{title}</h3>
      {items.length === 0 && <p className="text-sm text-zinc-500">Nothing yet.</p>}
      {items.map((item, i) => (
        <div key={i} className="relative rounded-xl border border-zinc-200 p-4 dark:border-zinc-800">
          <button type="button" className="absolute top-2 right-3 text-sm text-zinc-400 hover:text-red-600" onClick={() => onChange(items.filter((_, j) => j !== i))}>
            Remove
          </button>
          {render(item, (patch) => onChange(items.map((x, j) => (j === i ? { ...x, ...patch } : x))))}
        </div>
      ))}
      <Button type="button" variant="secondary" className="w-fit" onClick={() => onChange([...items, blank()])}>
        Add {title.toLowerCase().replace(/s$/, "")}
      </Button>
    </div>
  );
}

/** Review and edit the facts FindIntern is allowed to use, then confirm them. */
export function FactsEditor({ onConfirmed, reloadKey }: { onConfirmed?: () => void; reloadKey?: number }) {
  const { refresh } = useAuth();
  const [facts, setFacts] = useState<Facts | null>(null);
  const [confirmedAt, setConfirmedAt] = useState<string | null>(null);
  const [dirty, setDirty] = useState(false);
  const save = useAction();

  useEffect(() => {
    void api<Profile>("/profile").then((p) => {
      setFacts(p.facts);
      setConfirmedAt(p.facts_confirmed_at);
      setDirty(false);
    });
  }, [reloadKey]);

  if (!facts) return null;
  const update = (patch: Partial<Facts>) => { setFacts({ ...facts, ...patch }); setDirty(true); };
  const empty = !facts.skills.length && !facts.experience.length && !facts.projects.length && !facts.education.length;

  async function persist(confirm: boolean) {
    const saved = await save.run(
      () => api<Profile>("/profile/facts", { method: "PUT", json: { facts, confirm } }),
      confirm ? "Confirmed. FindIntern will only use these facts." : "Saved. Confirm when you're happy with it.",
    );
    if (saved) {
      setFacts(saved.facts);
      setConfirmedAt(saved.facts_confirmed_at);
      setDirty(false);
      await refresh();
      if (confirm) onConfirmed?.();
    }
  }

  return (
    <Card
      title="What FindIntern may say about you"
      description="Tailored resumes and answers use only what's here. Fix anything wrong and remove anything you don't want used."
    >
      <div className="flex flex-col gap-8">
        {confirmedAt && !dirty ? (
          <Alert tone="success">Confirmed on {new Date(confirmedAt).toLocaleDateString()}.</Alert>
        ) : (
          <Alert tone="warning">{empty ? "Upload a resume above, or add your details by hand." : "Not confirmed yet. Check everything, then press Confirm."}</Alert>
        )}
        <Textarea label="Short summary" value={facts.summary} onChange={(e) => update({ summary: e.target.value })} placeholder="Final-year CS student who builds backend systems…" />
        <TagInput label="Skills" values={facts.skills} onChange={(skills) => update({ skills })} placeholder="Python, React, SQL…" />
        <Section title="Experience" items={facts.experience} blank={blankExperience} onChange={(experience) => update({ experience })}
          render={(x, set) => (
            <div className="grid gap-3 sm:grid-cols-2">
              <Input label="Company" value={x.company} onChange={(e) => set({ company: e.target.value })} />
              <Input label="Title" value={x.title} onChange={(e) => set({ title: e.target.value })} />
              <Input label="Start" value={x.start} onChange={(e) => set({ start: e.target.value })} placeholder="May 2025" />
              <Input label="End" value={x.end} onChange={(e) => set({ end: e.target.value })} placeholder="Jul 2025 or Present" />
              <div className="sm:col-span-2"><BulletList label="What you did" items={x.bullets} onChange={(bullets) => set({ bullets })} /></div>
            </div>
          )}
        />
        <Section title="Projects" items={facts.projects} blank={blankProject} onChange={(projects) => update({ projects })}
          render={(x, set) => (
            <div className="grid gap-3 sm:grid-cols-2">
              <Input label="Name" value={x.name} onChange={(e) => set({ name: e.target.value })} />
              <Input label="Link" value={x.link} onChange={(e) => set({ link: e.target.value })} />
              <div className="sm:col-span-2"><TagInput label="Tech" values={x.tech} onChange={(tech) => set({ tech })} /></div>
              <div className="sm:col-span-2"><BulletList label="Highlights" items={x.bullets} onChange={(bullets) => set({ bullets })} /></div>
            </div>
          )}
        />
        <Section title="Education" items={facts.education} blank={blankEducation} onChange={(education) => update({ education })}
          render={(x, set) => (
            <div className="grid gap-3 sm:grid-cols-2">
              <Input label="Institution" value={x.institution} onChange={(e) => set({ institution: e.target.value })} />
              <Input label="Degree" value={x.degree} onChange={(e) => set({ degree: e.target.value })} placeholder="B.Tech" />
              <Input label="Field" value={x.field} onChange={(e) => set({ field: e.target.value })} placeholder="Computer Science" />
              <Input label="Grade" value={x.grade} onChange={(e) => set({ grade: e.target.value })} placeholder="CGPA 8.6/10" />
              <Input label="Start" value={x.start} onChange={(e) => set({ start: e.target.value })} />
              <Input label="End" value={x.end} onChange={(e) => set({ end: e.target.value })} placeholder="2026 (expected)" />
            </div>
          )}
        />
        <BulletList label="Achievements" items={facts.achievements} onChange={(achievements) => update({ achievements })} />
        <BulletList label="Certifications" items={facts.certifications} onChange={(certifications) => update({ certifications })} />
        <TagInput label="Languages" values={facts.languages} onChange={(languages) => update({ languages })} placeholder="English, Hindi…" />
        {save.error && <Alert tone="error">{save.error}</Alert>}
        {save.success && <Alert tone="success">{save.success}</Alert>}
        <div className="flex flex-wrap gap-3">
          <Button onClick={() => persist(true)} loading={save.pending} disabled={empty}>Confirm these facts</Button>
          <Button variant="secondary" onClick={() => persist(false)} disabled={save.pending || !dirty}>Save draft</Button>
        </div>
      </div>
    </Card>
  );
}
