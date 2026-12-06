"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { BookOpen, Briefcase, Check, ClipboardPaste, Copy, ExternalLink, Handshake, Mail, Plus, RefreshCw, Search, Sparkles, Trash2 } from "lucide-react";

import { GlassTabs } from "@/components/liquid-glass";
import { Alert, Badge, Button, Card, EmptyState, Input, Skeleton, Textarea, useAction } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { safeHref, timeAgo } from "@/lib/format";
import { REFERRAL_STATUS, type ParsedPost, type ReferralLead, type ReferralStatus } from "@/lib/referrals";

const NOTE_MAX = 300;

const TABS = [
  { key: "new", label: "To ask", match: ["new"] },
  { key: "asked", label: "Asked", match: ["asked"] },
  { key: "won", label: "Referred", match: ["referred", "applied"] },
  { key: "closed", label: "Closed", match: ["declined", "closed"] },
] as const;

const NEXT: { status: ReferralStatus; label: string; from: ReferralStatus[] }[] = [
  { status: "asked", label: "I sent it", from: ["new"] },
  { status: "referred", label: "They referred me", from: ["new", "asked"] },
  { status: "applied", label: "I applied", from: ["new", "asked", "referred"] },
  { status: "declined", label: "They said no", from: ["asked"] },
  { status: "closed", label: "Close", from: ["new", "asked", "referred", "applied"] },
  { status: "new", label: "Reopen", from: ["declined", "closed"] },
];

function CopyButton({ text, label }: { text: string; label: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <Button
      size="sm"
      variant="secondary"
      disabled={!text}
      icon={copied ? <Check className="size-3.5" /> : <Copy className="size-3.5" />}
      onClick={async () => {
        await navigator.clipboard.writeText(text);
        setCopied(true);
        setTimeout(() => setCopied(false), 1500);
      }}
    >
      {copied ? "Copied" : label}
    </Button>
  );
}

function PasteCard({ onSaved }: { onSaved: (lead: ReferralLead) => void }) {
  const [text, setText] = useState("");
  const [parsed, setParsed] = useState<ParsedPost | null>(null);
  const read = useAction();
  const save = useAction();
  const set = (patch: Partial<ParsedPost>) => setParsed((p) => (p ? { ...p, ...patch } : p));

  return (
    <Card
      title="Add a referral lead"
      description="Paste a LinkedIn or WhatsApp post where someone offers referrals, or just type the company. FindIntern reads only what you paste; it never opens LinkedIn."
    >
      <div className="flex flex-col gap-4">
        <Textarea
          label="The post"
          rows={6}
          maxLength={10000}
          value={text}
          onChange={(e) => {
            setText(e.target.value);
            setParsed(null);
          }}
          placeholder={"e.g. My team at Razorpay is hiring backend interns! Drop your resume and I'll refer…"}
        />
        {!parsed && (
          <div className="flex flex-wrap gap-2">
            <Button
              icon={<ClipboardPaste className="size-3.5" />}
              disabled={!text.trim()}
              loading={read.pending}
              onClick={async () => {
                const res = await read.run(() => api<ParsedPost>("/referrals/parse", { json: { text } }));
                if (res) setParsed(res);
              }}
            >
              Read the post
            </Button>
            <Button
              variant="ghost"
              onClick={() => setParsed({ company: "", role: "", poster_name: "", poster_headline: "", post_url: "", apply_url: "", contact_email: "", deadline: "", links: [] })}
            >
              Fill in by hand
            </Button>
          </div>
        )}
        {read.error && <Alert tone="error">{read.error}</Alert>}
        {parsed && (
          <form
            className="flex flex-col gap-4"
            onSubmit={async (e) => {
              e.preventDefault();
              const lead = await save.run(() => api<ReferralLead>("/referrals", { json: { ...parsed, links: undefined, post_text: text } }));
              if (lead) {
                setText("");
                setParsed(null);
                onSaved(lead);
              }
            }}
          >
            <p className="text-xs text-label-2">Check what we found. Anything we couldn&apos;t find is left empty, never guessed.</p>
            <div className="grid gap-3 sm:grid-cols-2">
              <Input label="Company" required value={parsed.company} onChange={(e) => set({ company: e.target.value })} />
              <Input label="Role" value={parsed.role} onChange={(e) => set({ role: e.target.value })} />
              <Input label="Who posted it" value={parsed.poster_name} onChange={(e) => set({ poster_name: e.target.value })} />
              <Input label="Their headline" value={parsed.poster_headline} onChange={(e) => set({ poster_headline: e.target.value })} />
              <Input label="Apply link" value={parsed.apply_url} onChange={(e) => set({ apply_url: e.target.value })} />
              <Input label="Email in the post" type="email" value={parsed.contact_email} onChange={(e) => set({ contact_email: e.target.value })} />
              <Input label="Post link" value={parsed.post_url} onChange={(e) => set({ post_url: e.target.value })} />
              <Input label="Deadline (as written)" value={parsed.deadline} onChange={(e) => set({ deadline: e.target.value })} />
            </div>
            {save.error && <Alert tone="error">{save.error}</Alert>}
            <div className="flex gap-2">
              <Button type="submit" loading={save.pending}>Save lead</Button>
              <Button variant="ghost" onClick={() => setParsed(null)}>Back</Button>
            </div>
          </form>
        )}
      </div>
    </Card>
  );
}

function LeadDetail({ lead, onChange }: { lead: ReferralLead; onChange: (l: ReferralLead | null) => void }) {
  const router = useRouter();
  const [note, setNote] = useState(lead.note);
  const [message, setMessage] = useState(lead.message);
  const [notes, setNotes] = useState(lead.notes);
  const act = useAction();
  const dirty = note !== lead.note || message !== lead.message || notes !== lead.notes;
  const apply = lead.apply_url || lead.job_url;

  async function call(path: string, method: "POST" | "PATCH" | "DELETE", json?: unknown) {
    const res = await act.run(() => api<ReferralLead>(`/referrals/${lead.id}${path}`, { method, json }));
    if (method === "DELETE") return onChange(null);
    if (res) {
      onChange(res);
      setNote(res.note);
      setMessage(res.message);
      setNotes(res.notes);
    }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_260px]">
      <div className="flex flex-col gap-4">
        {lead.note || lead.message ? (
          <>
            <Textarea label={`Connection note (${note.length}/${NOTE_MAX})`} rows={4} maxLength={NOTE_MAX} value={note} onChange={(e) => setNote(e.target.value)} />
            <Textarea label="Direct message" rows={10} maxLength={4000} value={message} onChange={(e) => setMessage(e.target.value)} />
            <div className="flex flex-wrap gap-2">
              <CopyButton text={note} label="Copy note" />
              <CopyButton text={message} label="Copy message" />
              <Button variant="ghost" icon={<RefreshCw className="size-3.5" />} loading={act.pending} onClick={() => call("/draft", "POST")}>Rewrite</Button>
            </div>
          </>
        ) : (
          <div className="flex flex-col items-start gap-3 rounded-2xl border border-dashed border-separator p-5 text-sm text-label-2">
            <p>Draft a short, specific ask from your confirmed facts: a connection note under 300 characters and a longer message. You copy it and send it yourself.</p>
            <Button icon={<Sparkles className="size-3.5" />} loading={act.pending} onClick={() => call("/draft", "POST")}>Draft my request</Button>
          </div>
        )}
        <Textarea label="Your notes" rows={3} maxLength={4000} value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Who you messaged, what they said…" />
        <div className="flex flex-wrap items-end gap-3">
          <Input
            label="Remind me to follow up"
            type="date"
            className="w-44"
            value={lead.follow_up_at ? lead.follow_up_at.slice(0, 10) : ""}
            onChange={(e) =>
              void call("", "PATCH", e.target.value ? { follow_up_at: new Date(`${e.target.value}T09:00:00`).toISOString() } : { clear_follow_up: true })
            }
          />
          {dirty && <Button variant="secondary" loading={act.pending} onClick={() => call("", "PATCH", { note, message, notes })}>Save</Button>}
        </div>
        {act.error && (
          <Alert tone="error">
            {act.error} {act.error.includes("facts") && <Link href="/profile" className="font-medium underline">Open Profile</Link>}
          </Alert>
        )}
        <div className="flex flex-wrap gap-2 border-t border-separator pt-4">
          {NEXT.filter((n) => n.from.includes(lead.status)).map((n) => (
            <Button key={n.status} size="sm" variant={n.status === "asked" || n.status === "referred" ? "primary" : "secondary"} onClick={() => call("", "PATCH", { status: n.status })}>
              {n.label}
            </Button>
          ))}
          {lead.contact_email && (
            <Button
              size="sm"
              variant="secondary"
              icon={<Mail className="size-3.5" />}
              onClick={async () => {
                const res = await act.run(() => api<{ outreach_id: string }>(`/referrals/${lead.id}/email`, { method: "POST" }));
                if (res) router.push(`/outreach?id=${res.outreach_id}`);
              }}
            >
              Email {lead.contact_email} instead
            </Button>
          )}
          <Button size="sm" variant="ghost" icon={<Trash2 className="size-3.5" />} onClick={() => call("", "DELETE")}>Delete</Button>
        </div>
      </div>

      <aside className="flex flex-col gap-5 text-sm">
        {lead.people_search.length > 0 && (
          <div>
            <h3 className="flex items-center gap-1.5 text-[13px] font-semibold text-label-2"><Search className="size-3.5" /> Find someone to ask</h3>
            <ul className="mt-2 flex flex-col gap-1.5">
              {lead.people_search.map((p) => (
                <li key={p.url}>
                  <a href={p.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-tint hover:underline">
                    {p.label} <ExternalLink className="size-3" />
                  </a>
                </li>
              ))}
            </ul>
            <p className="mt-1.5 text-[11px] text-label-3">Opens LinkedIn in your browser. Alumni and second-degree connections reply most.</p>
          </div>
        )}
        <div className="flex flex-col gap-1.5">
          {lead.post_url && <a href={safeHref(lead.post_url)} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-tint hover:underline">Open the post <ExternalLink className="size-3" /></a>}
          {apply && <a href={safeHref(apply)} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-tint hover:underline">Open the job <ExternalLink className="size-3" /></a>}
          {lead.deadline && <span className="text-label-2">Deadline: {lead.deadline}</span>}
        </div>
        {lead.evidence.length > 0 && (
          <div>
            <h3 className="text-[13px] font-semibold text-label-2">Where the claims come from</h3>
            <ul className="mt-2 flex flex-col gap-2 text-xs">
              {lead.evidence.map((e, i) => (
                <li key={i} className="flex gap-2 text-label">
                  {e.kind === "fact" ? <BookOpen className="mt-0.5 size-3.5 shrink-0 text-emerald-600" /> : <Briefcase className="mt-0.5 size-3.5 shrink-0 text-indigo-600" />}
                  {e.url ? <a href={safeHref(e.url)} target="_blank" rel="noreferrer" className="hover:underline">{e.label}</a> : <span>{e.label}</span>}
                </li>
              ))}
            </ul>
            <p className="mt-2 text-[11px] text-label-3">
              {lead.method.startsWith("llm") ? "Written by AI, then checked: claims your facts don't support were removed." : "Written from your confirmed facts with a template."}
            </p>
          </div>
        )}
        {lead.post_text && (
          <details className="text-xs">
            <summary className="cursor-pointer text-label-2">The post you pasted</summary>
            <p className="mt-2 whitespace-pre-wrap text-label-2">{lead.post_text}</p>
          </details>
        )}
      </aside>
    </div>
  );
}

export function ReferralBoard() {
  const router = useRouter();
  const params = useSearchParams();
  const selected = params.get("id");
  const [rows, setRows] = useState<ReferralLead[] | null>(null);
  const [tab, setTab] = useState<(typeof TABS)[number]["key"]>("new");
  const [adding, setAdding] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setRows(await api<ReferralLead[]>("/referrals"));
    } catch (err) {
      setError(errorMessage(err));
    }
  }, []);
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load();
  }, [load]);

  const inTab = (key: (typeof TABS)[number]["key"], r: ReferralLead) => (TABS.find((t) => t.key === key)!.match as readonly string[]).includes(r.status);
  const picked = rows?.find((r) => r.id === selected) ?? null;
  const shownTab = picked ? TABS.find((t) => inTab(t.key, picked))?.key ?? tab : tab;
  const listed = rows?.filter((r) => inTab(shownTab, r)) ?? [];
  const current = picked ?? listed[0] ?? null;
  const today = new Date().toISOString().slice(0, 10);

  function update(l: ReferralLead | null) {
    if (l === null) {
      setRows((rs) => rs?.filter((r) => r.id !== current?.id) ?? null);
      router.replace("/referrals");
      return;
    }
    setRows((rs) => rs?.map((r) => (r.id === l.id ? l : r)) ?? null);
  }

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-label">Referrals</h1>
          <p className="mt-1 max-w-2xl text-sm text-label-2">
            A referral gets your resume read. Save posts where people offer referrals, or start from any job with <em>Ask for a referral</em>.
            FindIntern drafts a short ask from your confirmed facts; you send it yourself.
          </p>
        </div>
        <Button size="sm" icon={<Plus className="size-3.5" />} onClick={() => setAdding((a) => !a)}>
          Add a lead
        </Button>
      </div>
      {(adding || rows?.length === 0) && (
        <PasteCard
          onSaved={(lead) => {
            setRows((rs) => [lead, ...(rs ?? [])]);
            setAdding(false);
            router.replace(`/referrals?id=${lead.id}`);
          }}
        />
      )}
      {error && <Alert tone="error">{error}</Alert>}

      {rows === null ? (
        <Skeleton className="h-40" />
      ) : rows.length === 0 ? (
        <EmptyState
          icon={<Handshake className="size-5" />}
          title="No referral leads yet"
          description="Paste a post above, or open a match and press Ask for a referral."
          action={<Link href="/matches"><Button variant="secondary">Open Matches</Button></Link>}
        />
      ) : (
        <>
          <div>
            <GlassTabs
              aria-label="Referral status tabs"
              value={shownTab}
              onValueChange={(next) => {
                setTab(next);
                router.replace("/referrals");
              }}
              options={TABS.map((t) => {
                const n = rows.filter((r) => inTab(t.key, r)).length;
                return {
                  value: t.key,
                  label: (
                    <span className="inline-flex items-center gap-1.5">
                      <span>{t.label}</span>
                      {n > 0 && <span className="rounded-full bg-black/10 px-1.5 py-0.5 tabular-nums text-[10px] dark:bg-white/15">{n}</span>}
                    </span>
                  ),
                };
              })}
            />
          </div>
          <div className="grid gap-6 lg:grid-cols-[280px_1fr]">
            <ul className="flex flex-col gap-2">
              {listed.length === 0 && <li className="rounded-2xl border border-dashed border-separator p-4 text-sm text-label-2">Nothing here yet.</li>}
              {listed.map((r) => (
                <li key={r.id}>
                  <button
                    onClick={() => router.replace(`/referrals?id=${r.id}`)}
                    aria-current={r.id === current?.id ? "true" : undefined}
                    className={`w-full rounded-2xl border p-3.5 text-left transition-[background-color,border-color,box-shadow] duration-200 ${r.id === current?.id ? "glass border-tint/60 ring-2 ring-tint/25" : "border-separator hover:bg-fill"}`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate text-sm font-semibold text-label">{r.company}</span>
                      <Badge tone={REFERRAL_STATUS[r.status].tone}>{REFERRAL_STATUS[r.status].label}</Badge>
                    </div>
                    <div className="mt-1 truncate text-xs text-label-2">{r.role || r.job_role || "Any role"}{r.poster_name ? ` · via ${r.poster_name}` : ""}</div>
                    <div className="mt-1 flex items-center gap-2 text-[11px] text-label-3">
                      {r.follow_up_at && r.follow_up_at.slice(0, 10) <= today && !["closed", "declined"].includes(r.status) && <Badge tone="warning">Follow up</Badge>}
                      {timeAgo(r.updated_at)}
                    </div>
                  </button>
                </li>
              ))}
            </ul>
            {current ? (
              <Card>
                <div className="mb-4 flex flex-wrap items-center gap-2">
                  <h2 className="text-lg font-semibold text-label">{current.company}</h2>
                  {(current.role || current.job_role) && <Badge tone="neutral">{current.role || current.job_role}</Badge>}
                  {current.poster_name && <span className="text-sm text-label-2">via {current.poster_name}{current.poster_headline ? `, ${current.poster_headline}` : ""}</span>}
                </div>
                <LeadDetail key={`${current.id}-${current.updated_at}`} lead={current} onChange={update} />
              </Card>
            ) : (
              <div className="hidden items-center justify-center rounded-3xl border border-dashed border-separator p-10 text-sm text-label-2 lg:flex">Nothing in this tab.</div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
