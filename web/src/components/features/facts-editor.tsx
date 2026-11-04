"use client";

import { useEffect, useState } from "react";
import {
  Award,
  Briefcase,
  Code2,
  GraduationCap,
  Plus,
  Save,
  ShieldCheck,
  Trash2,
  Trophy,
} from "lucide-react";

import { Alert, Badge, Button, Card, Input, TagInput, Textarea, useAction } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Bullet, Education, Experience, Facts, Profile, Project } from "@/lib/types";

const blankExperience = (): Experience => ({ id: "", company: "", title: "", location: "", start: "", end: "", bullets: [] });
const blankProject = (): Project => ({ id: "", name: "", link: "", tech: [], bullets: [] });
const blankEducation = (): Education => ({ id: "", institution: "", degree: "", field: "", start: "", end: "", grade: "" });

function BulletList({ items, onChange, label }: { items: Bullet[]; onChange: (b: Bullet[]) => void; label: string }) {
  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center justify-between">
        <span className="text-xs font-semibold text-zinc-700 dark:text-zinc-300">{label}</span>
        <button
          type="button"
          className="inline-flex items-center gap-1 text-xs font-semibold text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-white"
          onClick={() => onChange([...items, { id: "", text: "" }])}
        >
          <Plus className="size-3" />
          <span>Add bullet</span>
        </button>
      </div>

      {items.length === 0 ? (
        <p className="text-xs text-zinc-400 italic">No bullet points yet.</p>
      ) : (
        items.map((b, i) => (
          <div key={b.id || i} className="flex items-center gap-2">
            <span className="text-xs text-zinc-400">•</span>
            <input
              aria-label={label || "Line"}
              className="flex-1 rounded-xl border border-zinc-200 bg-white px-3 py-1.5 text-xs shadow-xs outline-none focus:border-zinc-900 focus:ring-2 focus:ring-zinc-900/10 dark:border-zinc-800 dark:bg-zinc-900 dark:focus:border-zinc-400"
              value={b.text}
              placeholder="Describe your impact, tools, or outcome…"
              onChange={(e) => onChange(items.map((x, j) => (j === i ? { ...x, text: e.target.value } : x)))}
            />
            <button
              type="button"
              aria-label="Remove line"
              className="rounded-lg p-1 text-zinc-400 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-950/40"
              onClick={() => onChange(items.filter((_, j) => j !== i))}
            >
              <Trash2 className="size-3.5" />
            </button>
          </div>
        ))
      )}
    </div>
  );
}

function Section<T>({
  title,
  icon,
  items,
  onChange,
  blank,
  render,
}: {
  title: string;
  icon: React.ReactNode;
  items: T[];
  onChange: (items: T[]) => void;
  blank: () => T;
  render: (item: T, update: (patch: Partial<T>) => void) => React.ReactNode;
}) {
  return (
    <div className="flex flex-col gap-3 rounded-2xl border border-zinc-200/80 bg-zinc-50/40 p-4 dark:border-zinc-800/80 dark:bg-zinc-900/40">
      <div className="flex items-center justify-between border-b border-zinc-200/60 pb-3 dark:border-zinc-800/60">
        <div className="flex items-center gap-2">
          <div className="text-zinc-500 dark:text-zinc-400">{icon}</div>
          <h3 className="font-semibold text-sm text-zinc-900 dark:text-white">{title}</h3>
          <span className="rounded-full bg-zinc-200/60 px-2 py-0.5 font-mono text-[11px] text-zinc-600 dark:bg-zinc-800 dark:text-zinc-400">
            {items.length}
          </span>
        </div>
        <Button
          type="button"
          size="sm"
          variant="secondary"
          icon={<Plus className="size-3" />}
          onClick={() => onChange([...items, blank()])}
        >
          Add {title.toLowerCase().replace(/s$/, "")}
        </Button>
      </div>

      {items.length === 0 ? (
        <p className="py-4 text-center text-xs text-zinc-400 italic">No {title.toLowerCase()} added yet.</p>
      ) : (
        <div className="flex flex-col gap-3">
          {items.map((item, i) => (
            <div
              key={i}
              className="relative rounded-xl border border-zinc-200/80 bg-white p-4 shadow-xs dark:border-zinc-800 dark:bg-zinc-950/80"
            >
              <button
                type="button"
                aria-label="Remove item"
                className="absolute top-3 right-3 rounded-lg p-1.5 text-zinc-400 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-950/40"
                onClick={() => onChange(items.filter((_, j) => j !== i))}
              >
                <Trash2 className="size-4" />
              </button>
              <div className="pr-8">
                {render(item, (patch) =>
                  onChange(items.map((x, j) => (j === i ? { ...x, ...patch } : x))),
                )}
              </div>
            </div>
          ))}
        </div>
      )}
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
  const update = (patch: Partial<Facts>) => {
    setFacts({ ...facts, ...patch });
    setDirty(true);
  };
  const empty = !facts.skills.length && !facts.experience.length && !facts.projects.length && !facts.education.length;

  async function persist(confirm: boolean) {
    const saved = await save.run(
      () => api<Profile>("/profile/facts", { method: "PUT", json: { facts, confirm } }),
      confirm ? "Facts confirmed. Tailored resumes will be built from these." : "Draft saved.",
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
      title="Your confirmed facts"
      description="Tailored resumes and answers are built from these facts. Added skills, numbers and tools are undone automatically, so make sure this list is right."
      icon={<ShieldCheck className="size-5 text-emerald-500" />}
      actions={
        confirmedAt && !dirty ? (
          <Badge tone="success">Confirmed</Badge>
        ) : (
          <Badge tone="warning">Not confirmed</Badge>
        )
      }
    >
      <div className="flex flex-col gap-6">
        {confirmedAt && !dirty ? (
          <Alert tone="success">
            Confirmed on {new Date(confirmedAt).toLocaleDateString()}. Tailored resumes use these facts.
          </Alert>
        ) : (
          <Alert tone="warning">
            {empty
              ? "Upload a resume or add your details below to enable tailoring."
              : "Not confirmed yet. Review your details below, then click Confirm these facts."}
          </Alert>
        )}

        <Textarea
          label="Professional Summary / Bio"
          value={facts.summary}
          onChange={(e) => update({ summary: e.target.value })}
          placeholder="Final-year CS student passionate about distributed systems and cloud architecture…"
        />

        <TagInput
          label="Skills & Technologies"
          values={facts.skills}
          onChange={(skills) => update({ skills })}
          placeholder="Python, Go, React, PostgreSQL, Docker…"
          hint="Skills the AI may emphasize in resumes."
        />

        <Section
          title="Experience"
          icon={<Briefcase className="size-4" />}
          items={facts.experience}
          blank={blankExperience}
          onChange={(experience) => update({ experience })}
          render={(x, set) => (
            <div className="grid gap-3 sm:grid-cols-2">
              <Input label="Company" value={x.company} onChange={(e) => set({ company: e.target.value })} placeholder="Acme Labs" />
              <Input label="Title" value={x.title} onChange={(e) => set({ title: e.target.value })} placeholder="Backend Intern" />
              <Input label="Start Date" value={x.start} onChange={(e) => set({ start: e.target.value })} placeholder="May 2025" />
              <Input label="End Date" value={x.end} onChange={(e) => set({ end: e.target.value })} placeholder="Aug 2025 or Present" />
              <div className="sm:col-span-2">
                <BulletList label="Key Contributions & Impact" items={x.bullets} onChange={(bullets) => set({ bullets })} />
              </div>
            </div>
          )}
        />

        <Section
          title="Projects"
          icon={<Code2 className="size-4" />}
          items={facts.projects}
          blank={blankProject}
          onChange={(projects) => update({ projects })}
          render={(x, set) => (
            <div className="grid gap-3 sm:grid-cols-2">
              <Input label="Project Name" value={x.name} onChange={(e) => set({ name: e.target.value })} placeholder="FindIntern" />
              <Input label="Repository / Demo Link" value={x.link} onChange={(e) => set({ link: e.target.value })} placeholder="https://github.com/..." />
              <div className="sm:col-span-2">
                <TagInput label="Technologies Used" values={x.tech} onChange={(tech) => set({ tech })} placeholder="FastAPI, Redis, Next.js..." />
              </div>
              <div className="sm:col-span-2">
                <BulletList label="Highlights & Results" items={x.bullets} onChange={(bullets) => set({ bullets })} />
              </div>
            </div>
          )}
        />

        <Section
          title="Education"
          icon={<GraduationCap className="size-4" />}
          items={facts.education}
          blank={blankEducation}
          onChange={(education) => update({ education })}
          render={(x, set) => (
            <div className="grid gap-3 sm:grid-cols-2">
              <Input label="Institution" value={x.institution} onChange={(e) => set({ institution: e.target.value })} placeholder="National Institute of Technology" />
              <Input label="Degree" value={x.degree} onChange={(e) => set({ degree: e.target.value })} placeholder="B.Tech" />
              <Input label="Field of Study" value={x.field} onChange={(e) => set({ field: e.target.value })} placeholder="Computer Science" />
              <Input label="Grade / GPA" value={x.grade} onChange={(e) => set({ grade: e.target.value })} placeholder="CGPA 8.8 / 10" />
              <Input label="Start Year" value={x.start} onChange={(e) => set({ start: e.target.value })} placeholder="2022" />
              <Input label="Graduation Year" value={x.end} onChange={(e) => set({ end: e.target.value })} placeholder="2026 (expected)" />
            </div>
          )}
        />

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="rounded-xl border border-zinc-200/80 bg-zinc-50/40 p-4 dark:border-zinc-800/80 dark:bg-zinc-900/40">
            <div className="mb-2 flex items-center gap-2">
              <Trophy className="size-4 text-zinc-500" />
              <h4 className="font-semibold text-xs text-zinc-900 dark:text-white">Achievements</h4>
            </div>
            <BulletList label="" items={facts.achievements} onChange={(achievements) => update({ achievements })} />
          </div>

          <div className="rounded-xl border border-zinc-200/80 bg-zinc-50/40 p-4 dark:border-zinc-800/80 dark:bg-zinc-900/40">
            <div className="mb-2 flex items-center gap-2">
              <Award className="size-4 text-zinc-500" />
              <h4 className="font-semibold text-xs text-zinc-900 dark:text-white">Certifications</h4>
            </div>
            <BulletList label="" items={facts.certifications} onChange={(certifications) => update({ certifications })} />
          </div>
        </div>

        <TagInput
          label="Languages Spoken"
          values={facts.languages}
          onChange={(languages) => update({ languages })}
          placeholder="English, Hindi, German…"
        />

        {save.error && <Alert tone="error">{save.error}</Alert>}
        {save.success && <Alert tone="success">{save.success}</Alert>}

        <div className="flex flex-wrap items-center gap-3 border-t border-zinc-100 pt-4 dark:border-zinc-800">
          <Button
            onClick={() => persist(true)}
            loading={save.pending}
            disabled={empty}
            icon={<ShieldCheck className="size-4" />}
          >
            Confirm these facts
          </Button>
          <Button
            variant="secondary"
            onClick={() => persist(false)}
            disabled={save.pending || !dirty}
            icon={<Save className="size-4" />}
          >
            Save draft
          </Button>
          <span className="text-xs text-zinc-400">
            {dirty ? "Unsaved changes" : "All changes up to date"}
          </span>
        </div>
      </div>
    </Card>
  );
}
