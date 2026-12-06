"use client";

import { useCallback, useEffect, useState } from "react";
import { AtSign, ExternalLink, Lock, Trash2, UserPlus } from "lucide-react";

import { Alert, Badge, Button, Input, Skeleton, useAction } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { safeHref, timeAgo } from "@/lib/format";

export type Contact = {
  id: string;
  company: string;
  email: string;
  name: string;
  title: string;
  kind: "role" | "person";
  source: "job" | "hn" | "student";
  source_url: string;
  free_mail: boolean;
  found_at: string;
  mine: boolean;
};
type CompanyContactsData = { company_norm: string; contacts: Contact[]; linkedin_search: string };

const SOURCE: Record<Contact["source"], string> = {
  job: "in their job listing",
  hn: "in their Hacker News hiring post",
  student: "added by you",
};

/** Hiring addresses a company published, plus any you added. Never guessed. */
export function CompanyContacts({
  company,
  companyNorm,
  onPick,
}: {
  company: string;
  companyNorm: string;
  onPick?: (c: Contact) => void;
}) {
  const [data, setData] = useState<CompanyContactsData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);
  const [form, setForm] = useState({ email: "", name: "", title: "" });
  const save = useAction();

  const load = useCallback(async () => {
    try {
      setData(
        await api<CompanyContactsData>(`/companies/${encodeURIComponent(companyNorm)}/contacts`, { query: { company } }),
      );
    } catch (err) {
      setError(errorMessage(err));
    }
  }, [company, companyNorm]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load();
  }, [load]);

  async function add(e: React.FormEvent) {
    e.preventDefault();
    const res = await save.run(() => api<Contact>("/contacts", { json: { company, ...form } }));
    if (res) {
      setForm({ email: "", name: "", title: "" });
      setAdding(false);
      void load();
    }
  }

  async function remove(c: Contact) {
    await api(`/contacts/${c.id}`, { method: "DELETE" }).catch(() => undefined);
    void load();
  }

  if (error) return <Alert tone="error">{error}</Alert>;
  if (!data) return <Skeleton className="h-16" />;

  return (
    <div className="flex flex-col gap-3 rounded-xl bg-zinc-50 p-4 text-sm dark:bg-zinc-900/50">
      {data.contacts.length === 0 ? (
        <p className="text-zinc-500">
          {company} hasn&apos;t published a hiring email that FindIntern has seen. Check their careers page, or find the
          right person on LinkedIn and add their address yourself.
        </p>
      ) : (
        <ul className="flex flex-col gap-2">
          {data.contacts.map((c) => (
            <li key={c.id} className="flex flex-wrap items-center gap-2">
              {c.mine ? <Lock className="size-3.5 text-zinc-400" /> : <AtSign className="size-3.5 text-zinc-400" />}
              <span className="font-medium text-zinc-900 dark:text-white">{c.email}</span>
              {c.name && <span className="text-zinc-600 dark:text-zinc-400">{c.name}{c.title && `, ${c.title}`}</span>}
              {c.kind === "role" && <Badge tone="neutral">Hiring inbox</Badge>}
              {c.free_mail && <Badge tone="warning">Personal webmail</Badge>}
              <span className="text-xs text-zinc-500">
                {c.source_url ? (
                  <a href={safeHref(c.source_url)} target="_blank" rel="noreferrer" className="hover:underline">
                    Published {SOURCE[c.source]}
                  </a>
                ) : (
                  SOURCE[c.source]
                )}{" "}
                · {timeAgo(c.found_at)}
              </span>
              <span className="ml-auto flex gap-1">
                {onPick && <Button size="sm" variant="secondary" onClick={() => onPick(c)}>Use</Button>}
                {c.mine && (
                  <Button size="sm" variant="ghost" icon={<Trash2 className="size-3.5" />} onClick={() => remove(c)}>
                    Remove
                  </Button>
                )}
              </span>
            </li>
          ))}
        </ul>
      )}
      <div className="flex flex-wrap items-center gap-3 text-xs">
        <a href={safeHref(data.linkedin_search)} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 font-medium text-indigo-600 hover:underline dark:text-indigo-400">
          Find the founder or recruiter on LinkedIn <ExternalLink className="size-3" />
        </a>
        <button onClick={() => setAdding((a) => !a)} className="inline-flex items-center gap-1 font-medium text-zinc-700 hover:underline dark:text-zinc-300">
          <UserPlus className="size-3" /> Add a contact you found
        </button>
      </div>
      {adding && (
        <form onSubmit={add} className="grid gap-3 sm:grid-cols-[2fr_1fr_1fr_auto] sm:items-end">
          <Input label="Email" type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          <Input label="Name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          <Input label="Role" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} placeholder="Founder" />
          <Button type="submit" size="sm" loading={save.pending}>Save</Button>
          <p className="text-xs text-zinc-500 sm:col-span-4">Only you can see addresses you add.</p>
          {save.error && <div className="sm:col-span-4"><Alert tone="error">{save.error}</Alert></div>}
        </form>
      )}
    </div>
  );
}
