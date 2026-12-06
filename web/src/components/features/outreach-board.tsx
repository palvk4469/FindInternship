"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { AtSign, BookOpen, Briefcase, CalendarClock, CheckCircle2, Mail, MessageSquareReply, Paperclip, Plus, RefreshCw, Send, Sparkles, Trash2, TrendingUp, X } from "lucide-react";

import { GlassTabs } from "@/components/liquid-glass";
import { CompanyContacts } from "@/components/features/company-contacts";
import { HappyAsk } from "@/components/features/happy-ask";
import { SignalChip } from "@/components/features/signal-chip";
import { Alert, Badge, Button, Card, EmptyState, Input, ScoreGauge, Skeleton, Textarea, Toggle, useAction } from "@/components/ui";
import { ApiError, api, errorMessage } from "@/lib/api";
import { safeHref, timeAgo } from "@/lib/format";
import { REPLY_KIND, type Outreach } from "@/lib/outreach";

const TABS = [
  { key: "draft", label: "Drafts", match: ["draft", "failed"] },
  { key: "sent", label: "Sent", match: ["queued", "sending", "sent"] },
  { key: "replied", label: "Replied", match: ["replied"] },
  { key: "closed", label: "Closed", match: ["closed"] },
] as const;

const STATUS: Record<Outreach["status"], { label: string; tone: "neutral" | "success" | "warning" | "error" | "brand" }> = {
  draft: { label: "Draft", tone: "neutral" },
  queued: { label: "Sending soon", tone: "brand" },
  sending: { label: "Sending", tone: "brand" },
  sent: { label: "Sent", tone: "success" },
  replied: { label: "Replied", tone: "success" },
  failed: { label: "Failed", tone: "error" },
  closed: { label: "Closed", tone: "neutral" },
};

function VoiceSample() {
  const [sample, setSample] = useState<string | null>(null);
  const save = useAction();
  useEffect(() => {
    void api<{ sample: string }>("/outreach/voice").then((r) => setSample(r.sample)).catch(() => setSample(""));
  }, []);
  if (sample === null) return null;
  return (
    <details className="rounded-2xl border border-separator p-4 text-sm">
      <summary className="cursor-pointer font-medium text-zinc-800 dark:text-zinc-200">
        Make drafts sound like you {sample ? <Badge tone="success">Sample saved</Badge> : null}
      </summary>
      <div className="mt-3 flex flex-col gap-3">
        <Textarea
          label="Paste an email or message you wrote"
          rows={5}
          maxLength={3000}
          value={sample}
          onChange={(e) => setSample(e.target.value)}
          hint="The AI copies your tone and sentence length, never the content. Leave out anything private."
        />
        <div className="flex items-center gap-3">
          <Button size="sm" loading={save.pending} onClick={() => save.run(() => api("/outreach/voice", { method: "PUT", json: { sample } }), "Saved.")}>Save</Button>
          {save.success && <span className="text-xs text-emerald-600">{save.success}</span>}
        </div>
      </div>
    </details>
  );
}

function FollowUps({ item, onChange }: { item: Outreach; onChange: (o: Outreach) => void }) {
  const [body, setBody] = useState(item.followup_body);
  const act = useAction();

  async function call(path: string, method: "POST" | "DELETE" | "PATCH", json?: unknown) {
    const res = await act.run(() => api<Outreach>(`/outreach/${item.id}${path}`, { method, json }));
    if (res) onChange(res);
  }

  if (item.status === "replied") {
    const kind = item.reply_kind ? REPLY_KIND[item.reply_kind] : null;
    return (
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-emerald-200 bg-emerald-50/60 p-4 text-sm text-emerald-900 dark:border-emerald-900/60 dark:bg-emerald-950/30 dark:text-emerald-200">
        <div className="flex flex-wrap items-center gap-2">
          <MessageSquareReply className="size-4" />
          <span>{item.company} replied{item.replied_at ? ` ${timeAgo(item.replied_at)}` : ""}.</span>
          {kind && <Badge tone={kind.tone}>{kind.label}</Badge>}
          <span className="text-xs text-emerald-800/80 dark:text-emerald-300/80">No more follow-ups. Answer them from your inbox.</span>
        </div>
        <Link href={`/prep?outreach=${item.id}`}>
          <Button size="sm" variant="secondary" icon={<BookOpen className="size-3.5" />}>
            Prepare for interview
          </Button>
        </Link>
      </div>
    );
  }
  if (item.status !== "sent") return null;

  return (
    <div className="flex flex-col gap-3 rounded-2xl border border-separator p-4 text-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 font-semibold text-zinc-900 dark:text-white">
          <CalendarClock className="size-4" /> Follow-ups ({item.followups_sent}/2 sent)
        </h3>
        <Button size="sm" variant="secondary" icon={<MessageSquareReply className="size-3.5" />} loading={act.pending} onClick={() => call("/replied", "POST")}>
          They replied
        </Button>
      </div>
      {item.followup_status === "ready" ? (
        <>
          <Textarea label="Follow-up, sent in the same thread" rows={6} maxLength={4000} value={body} onChange={(e) => setBody(e.target.value)} />
          <div className="flex flex-wrap gap-2">
            <Button size="sm" icon={<Send className="size-3.5" />} loading={act.pending} onClick={() => call("/followup", "POST", { body })}>Send follow-up</Button>
            <Button size="sm" variant="ghost" onClick={() => call("/followup", "DELETE")}>No more follow-ups</Button>
          </div>
        </>
      ) : item.followup_status === "queued" || item.followup_status === "sending" ? (
        <p className="text-zinc-600 dark:text-zinc-400">Follow-up on its way, in the same thread.</p>
      ) : item.next_followup_at ? (
        <>
          <p className="text-zinc-600 dark:text-zinc-400">
            If they haven&apos;t replied, a short follow-up is ready for you on {new Date(item.next_followup_at).toLocaleDateString()}. It stops as soon as they answer.
          </p>
          <div className="flex flex-wrap items-center gap-3">
            <Toggle
              label="Send follow-ups without asking me"
              checked={item.auto_followup}
              onChange={(auto_followup) => void call("", "PATCH", { auto_followup })}
            />
            <Button size="sm" variant="ghost" onClick={() => call("/followup", "DELETE")}>No follow-ups</Button>
          </div>
        </>
      ) : (
        <p className="text-zinc-600 dark:text-zinc-400">No more follow-ups planned.</p>
      )}
      {act.error && <Alert tone="error">{act.error}</Alert>}
    </div>
  );
}

function Editor({ item, onChange }: { item: Outreach; onChange: (o: Outreach | null) => void }) {
  const [form, setForm] = useState({ to_address: item.to_address, to_name: item.to_name, subject: item.subject, body: item.body });
  const [needsOverride, setNeedsOverride] = useState(false);
  const act = useAction();
  const draft = item.status === "draft" || item.status === "failed";
  const dirty =
    form.to_address !== item.to_address || form.to_name !== item.to_name || form.subject !== item.subject || form.body !== item.body;

  async function save(): Promise<Outreach | undefined> {
    const res = await act.run(() => api<Outreach>(`/outreach/${item.id}`, { method: "PATCH", json: { ...form, to_address: form.to_address || null } }));
    if (res) onChange(res);
    return res;
  }
  async function send(override = false) {
    if (dirty && !(await save())) return;
    try {
      const res = await act.run(async () => {
        try {
          return await api<Outreach>(`/outreach/${item.id}/send`, { json: { override_quality: override } });
        } catch (err) {
          if (err instanceof ApiError && err.data.code === "quality") setNeedsOverride(true);
          throw err;
        }
      });
      if (res) onChange(res);
    } catch (err) {
      act.setError(errorMessage(err));
    }
  }
  async function simple(path: string, method: "POST" | "DELETE" = "POST") {
    const res = await act.run(() => api<Outreach>(`/outreach/${item.id}${path}`, { method }));
    if (method === "DELETE") onChange(null);
    else if (res) {
      onChange(res);
      setForm({ to_address: res.to_address, to_name: res.to_name, subject: res.subject, body: res.body });
    }
  }

  const words = form.body.split(/\s+/).filter(Boolean).length;
  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_260px]">
      <div className="flex flex-col gap-4">
        <div className="grid gap-3 sm:grid-cols-2">
          <Input label="To" type="email" value={form.to_address} disabled={!draft} onChange={(e) => setForm({ ...form, to_address: e.target.value })} placeholder="careers@company.com" />
          <Input label="Their name (optional)" value={form.to_name} disabled={!draft} onChange={(e) => setForm({ ...form, to_name: e.target.value })} />
        </div>
        {draft && (
          <details className="rounded-xl border border-separator p-3 text-xs" open={!form.to_address}>
            <summary className="flex cursor-pointer items-center gap-1.5 font-medium text-zinc-700 dark:text-zinc-300">
              <AtSign className="size-3.5" /> Find or pick a contact for {item.company}
            </summary>
            <div className="mt-3">
              <CompanyContacts
                company={item.company}
                companyNorm={item.company_norm}
                onPick={(c) => setForm((f) => ({ ...f, to_address: c.email, to_name: c.name || f.to_name }))}
              />
            </div>
          </details>
        )}
        <Input label="Subject" value={form.subject} disabled={!draft} onChange={(e) => setForm({ ...form, subject: e.target.value })} />
        <Textarea label={`Email (${words} words)`} rows={14} value={form.body} disabled={!draft} onChange={(e) => setForm({ ...form, body: e.target.value })} />
        <p className="flex items-center gap-1.5 text-xs text-zinc-500">
          <Paperclip className="size-3.5" />
          {item.has_attachment ? "Your resume is attached." : "No resume attached. Upload one on the Resumes page."}
        </p>
        {item.error && <Alert tone="warning">{item.error}</Alert>}
        {act.error && <Alert tone="error">{act.error}</Alert>}
        <div className="flex flex-wrap gap-2">
          {draft && (
            <>
              <Button icon={<Send className="size-3.5" />} loading={act.pending} onClick={() => send(false)}>Send from my email</Button>
              {needsOverride && <Button variant="secondary" onClick={() => send(true)}>Send anyway</Button>}
              {dirty && <Button variant="secondary" onClick={save}>Save</Button>}
              <Button variant="ghost" icon={<RefreshCw className="size-3.5" />} onClick={() => simple("/regenerate")}>Rewrite</Button>
              <Button variant="ghost" icon={<Trash2 className="size-3.5" />} onClick={() => simple("", "DELETE")}>Delete</Button>
            </>
          )}
          {item.status === "queued" && <Button variant="secondary" icon={<X className="size-3.5" />} onClick={() => simple("/cancel")}>Stop sending</Button>}
          {["sent", "replied"].includes(item.status) && <Button variant="ghost" onClick={() => simple("/close")}>Close</Button>}
        </div>
        <FollowUps key={item.followup_status + item.followups_sent} item={item} onChange={onChange} />
      </div>

      <aside className="flex flex-col gap-5">
        <div className="flex items-center gap-3">
          <ScoreGauge score={item.quality} size={56} />
          <div>
            <div className="text-sm font-semibold text-zinc-900 dark:text-white">Reply-worthiness</div>
            <div className="text-xs text-zinc-500">{item.quality >= 75 ? "Strong" : item.quality >= 40 ? "Could be sharper" : "Likely ignored"}</div>
          </div>
        </div>
        {item.quality_notes.length > 0 && (
          <ul className="flex flex-col gap-1.5 text-xs text-zinc-600 dark:text-zinc-400">
            {item.quality_notes.map((n) => <li key={n}>• {n}</li>)}
          </ul>
        )}
        <div>
          <h3 className="text-[13px] font-semibold text-zinc-500">Where the claims come from</h3>
          <ul className="mt-2 flex flex-col gap-2 text-xs">
            {item.evidence.map((e, i) => (
              <li key={i} className="flex gap-2 text-zinc-700 dark:text-zinc-300">
                {e.kind === "fact" ? <BookOpen className="mt-0.5 size-3.5 shrink-0 text-emerald-600" /> : e.kind === "signal" ? <TrendingUp className="mt-0.5 size-3.5 shrink-0 text-violet-600" /> : <Briefcase className="mt-0.5 size-3.5 shrink-0 text-indigo-600" />}
                {e.url ? <a href={safeHref(e.url)} target="_blank" rel="noreferrer" className="hover:underline">{e.label}</a> : <span>{e.label}</span>}
              </li>
            ))}
          </ul>
          <p className="mt-2 text-[11px] text-zinc-400">
            {item.method.startsWith("llm") ? "Written by AI, then checked: claims your facts don't support were removed." : "Written from your confirmed facts with a template."}
          </p>
        </div>
      </aside>
    </div>
  );
}

export function OutreachBoard() {
  const router = useRouter();
  const params = useSearchParams();
  const selected = params.get("id");
  const [rows, setRows] = useState<Outreach[] | null>(null);
  const [tab, setTab] = useState<(typeof TABS)[number]["key"]>("draft");
  const [error, setError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [newCo, setNewCo] = useState("");
  const [newEmail, setNewEmail] = useState("");
  const startNew = useAction();

  const load = useCallback(async () => {
    try {
      setRows(await api<Outreach[]>("/outreach"));
    } catch (err) {
      setError(errorMessage(err));
    }
  }, []);
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load();
  }, [load]);

  const picked = rows?.find((r) => r.id === selected) ?? null;
  const shownTab = picked ? TABS.find((t) => (t.match as readonly string[]).includes(picked.status))?.key ?? tab : tab;
  const listed = rows?.filter((r) => (TABS.find((t) => t.key === shownTab)!.match as readonly string[]).includes(r.status)) ?? [];
  // Open the first email of the tab so the editor is never an empty pane.
  const current = picked ?? listed[0] ?? null;

  function update(o: Outreach | null) {
    if (o === null) {
      setRows((rs) => rs?.filter((r) => r.id !== current?.id) ?? null);
      router.replace("/outreach");
      return;
    }
    setRows((rs) => rs?.map((r) => (r.id === o.id ? o : r)) ?? null);
  }

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-zinc-900 dark:text-white">Outreach</h1>
          <p className="mt-1 max-w-2xl text-sm text-zinc-500">
            Short, personal emails to the people who hire, written from your confirmed facts and the company&apos;s news.
            Nothing is sent until you press Send, and it goes from your own email. Start one from{" "}
            <Link href="/hiring-now" className="font-medium text-indigo-600 hover:underline dark:text-indigo-400">Hiring now</Link>, any job, or draft one right here.
          </p>
        </div>
        <Button size="sm" icon={<Plus className="size-3.5" />} onClick={() => setCreating((c) => !c)}>
          New outreach
        </Button>
      </div>
      {creating && (
        <Card title="Draft a new outreach email" description="Enter a company name (and optionally the contact email you found).">
          <form
            className="grid gap-3 sm:grid-cols-[1fr_1fr_auto] sm:items-end"
            onSubmit={async (e) => {
              e.preventDefault();
              const created = await startNew.run(() =>
                api<Outreach>("/outreach", {
                  json: { company: newCo.trim(), ...(newEmail.trim() ? { to_address: newEmail.trim() } : {}) },
                }),
              );
              if (created) {
                setNewCo("");
                setNewEmail("");
                setCreating(false);
                await load();
                router.replace(`/outreach?id=${created.id}`);
              }
            }}
          >
            <Input label="Company" required value={newCo} onChange={(e) => setNewCo(e.target.value)} placeholder="e.g. Acme Labs" />
            <Input label="To email (optional)" type="email" value={newEmail} onChange={(e) => setNewEmail(e.target.value)} placeholder="founder@acme.in" />
            <Button type="submit" loading={startNew.pending}>Draft email</Button>
            {startNew.error && <div className="sm:col-span-3"><Alert tone="error">{startNew.error}</Alert></div>}
          </form>
        </Card>
      )}
      <VoiceSample />
      {error && <Alert tone="error">{error}</Alert>}
      {rows?.some((r) => r.reply_kind === "positive") && <HappyAsk moment="reply" />}

      <div>
        <GlassTabs
          aria-label="Outreach status tabs"
          value={shownTab}
          onValueChange={(nextTab) => {
            setTab(nextTab);
            router.replace("/outreach");
          }}
          options={TABS.map((t) => {
            const n = rows?.filter((r) => (t.match as readonly string[]).includes(r.status)).length ?? 0;
            return {
              value: t.key,
              label: (
                <span className="inline-flex items-center gap-1.5">
                  <span>{t.label}</span>
                  {n > 0 && (
                    <span className="rounded-full bg-black/10 px-1.5 py-0.5 tabular-nums text-[10px] dark:bg-white/15">
                      {n}
                    </span>
                  )}
                </span>
              ),
            };
          })}
        />
      </div>

      {rows === null ? (
        <Skeleton className="h-40" />
      ) : rows.length === 0 ? (
        <EmptyState
          icon={<Mail className="size-5" />}
          title="No outreach yet"
          description="Open Hiring now, pick a company that just raised money or is hiring, and press Reach out."
          action={<Link href="/hiring-now"><Button icon={<Sparkles className="size-3.5" />}>Open Hiring now</Button></Link>}
        />
      ) : (
        <div className="grid gap-6 lg:grid-cols-[280px_1fr]">
          <ul className="flex flex-col gap-2">
            {listed.length === 0 && (
              <li className="rounded-2xl border border-dashed border-separator p-4 text-sm text-label-2">
                {shownTab === "sent" ? "Emails you send show up here, with follow-ups." : shownTab === "replied" ? "Replies land here. Turn on reply tracking in Settings to catch them automatically." : "Nothing here yet."}
              </li>
            )}
            {listed.map((r) => (
              <li key={r.id}>
                <button
                  onClick={() => router.replace(`/outreach?id=${r.id}`)}
                  aria-current={r.id === current?.id ? "true" : undefined}
                  className={`w-full rounded-2xl border p-3.5 text-left transition-[background-color,border-color,box-shadow] duration-200 ${r.id === current?.id ? "glass border-tint/60 ring-2 ring-tint/25" : "border-separator hover:bg-fill"}`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate font-semibold text-sm text-zinc-900 dark:text-white">{r.company}</span>
                    <Badge tone={STATUS[r.status].tone}>{STATUS[r.status].label}</Badge>
                  </div>
                  <div className="mt-1 truncate text-xs text-zinc-500">{r.subject || "No subject"}</div>
                  <div className="mt-1 flex items-center gap-2 text-[11px] text-zinc-400">
                    {r.status === "replied" && <CheckCircle2 className="size-3 text-emerald-600" />}
                    {r.followup_status === "ready" && <Badge tone="warning">Follow-up ready</Badge>}
                    {timeAgo(r.sent_at ?? r.created_at)} · {r.quality}/100
                  </div>
                </button>
              </li>
            ))}
          </ul>
          {current ? (
            <Card>
              <div className="mb-4 flex flex-wrap items-center gap-2">
                <h2 className="text-lg font-semibold text-zinc-900 dark:text-white">{current.company}</h2>
                {current.job_role && <Badge tone="neutral">{current.job_role}</Badge>}
                {current.signal && <SignalChip signal={current.signal} />}
              </div>
              <Editor key={`${current.id}-${current.status}`} item={current} onChange={update} />
            </Card>
          ) : (
            <div className="hidden items-center justify-center rounded-3xl border border-dashed border-separator p-10 text-sm text-label-2 lg:flex">
              Nothing in this tab.
            </div>
          )}
        </div>
      )}
    </div>
  );
}
