"use client";

import { useCallback, useEffect, useState } from "react";

import { Alert, Badge, Button, Card, Input, Select, useAction } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { timeAgo } from "@/lib/format";
import type { CompanyBoard, Message, Source } from "@/lib/types";

const STATUS_TONE: Record<string, "success" | "warning" | "error" | "neutral"> = {
  ok: "success", partial: "warning", failed: "error", blocked: "error", running: "neutral",
};

export default function SourcesPage() {
  const { user } = useAuth();
  const admin = !!user?.is_admin;
  const [sources, setSources] = useState<Source[]>([]);
  const [boards, setBoards] = useState<CompanyBoard[]>([]);
  const [notice, setNotice] = useState<{ tone: "success" | "error"; text: string } | null>(null);
  const [provider, setProvider] = useState<CompanyBoard["provider"]>("greenhouse");
  const [token, setToken] = useState("");
  const add = useAction();

  const reload = useCallback(async () => {
    const [s, b] = await Promise.all([api<Source[]>("/sources"), api<CompanyBoard[]>("/boards")]);
    setSources(s);
    setBoards(b);
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void reload().catch((err) => setNotice({ tone: "error", text: errorMessage(err) }));
  }, [reload]);

  async function act(fn: () => Promise<unknown>, ok?: string) {
    try {
      const res = await fn();
      const msg = ok ?? (res as Message | undefined)?.message;
      if (msg) setNotice({ tone: "success", text: msg });
      await reload();
    } catch (err) {
      setNotice({ tone: "error", text: errorMessage(err) });
    }
  }

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-semibold">Job sources</h1>
        <p className="mt-1 text-sm text-zinc-500">
          Where FindIntern looks for jobs. Sources are checked automatically every 6–12 hours, politely and within each site&apos;s rules.
          {!admin && " Only the admin can change these."}
        </p>
      </div>
      {notice && <Alert tone={notice.tone}>{notice.text}</Alert>}

      <div className="grid gap-4 md:grid-cols-2">
        {sources.map((s) => (
          <Card key={s.name}>
            <div className="flex flex-col gap-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <a href={s.homepage} target="_blank" rel="noreferrer" className="font-semibold hover:underline">{s.display_name}</a>
                  <p className="text-sm text-zinc-500">{s.open_jobs.toLocaleString("en-IN")} open jobs</p>
                </div>
                {!s.enabled ? <Badge>Off</Badge> : s.last_run ? <Badge tone={STATUS_TONE[s.last_run.status] ?? "neutral"}>{s.last_run.status}</Badge> : <Badge>Not run yet</Badge>}
              </div>
              <p className="text-xs text-zinc-500">{s.terms_note}</p>
              <p className="text-xs text-zinc-500">
                {s.last_run_at ? `Last checked ${timeAgo(s.last_run_at)}` : "Never checked"}
                {s.last_run && ` · ${s.last_run.new} new, ${s.last_run.duplicates} duplicates merged, ${s.last_run.closed} closed`}
              </p>
              {s.last_error && <Alert tone="warning">{s.last_error}</Alert>}
              {s.paused_until && new Date(s.paused_until) > new Date() && (
                <p className="text-xs text-amber-700 dark:text-amber-400">Paused until {new Date(s.paused_until).toLocaleString()} after errors.</p>
              )}
              {admin && (
                <div className="flex gap-2">
                  <Button variant="secondary" disabled={!s.enabled} onClick={() => act(() => api<Message>(`/sources/${s.name}/run`, { method: "POST" }))}>Check now</Button>
                  <Button variant="ghost" onClick={() => act(() => api<Message>(`/sources/${s.name}`, { method: "PATCH", json: { enabled: !s.enabled } }))}>
                    {s.enabled ? "Turn off" : "Turn on"}
                  </Button>
                </div>
              )}
            </div>
          </Card>
        ))}
      </div>

      <Card title="Company career boards" description="Companies whose Greenhouse, Lever or Ashby boards FindIntern checks. Find the board name in the company's careers URL, e.g. jobs.lever.co/cred → cred.">
        <div className="flex flex-col gap-4">
          {admin && (
            <form
              className="flex flex-wrap items-end gap-3"
              onSubmit={async (e) => {
                e.preventDefault();
                const board = await add.run(() => api<CompanyBoard>("/boards", { json: { provider, token: token.trim() } }));
                if (board) {
                  setToken("");
                  setNotice({ tone: "success", text: `Added ${board.company} (${board.job_count} open jobs). Fetching them now…` });
                  await reload();
                }
              }}
            >
              <Select label="Provider" value={provider} onChange={(e) => setProvider(e.target.value as CompanyBoard["provider"])}>
                <option value="greenhouse">Greenhouse</option>
                <option value="lever">Lever</option>
                <option value="ashby">Ashby</option>
              </Select>
              <Input label="Board name" required value={token} onChange={(e) => setToken(e.target.value)} placeholder="e.g. razorpaysoftwareprivatelimited" />
              <Button type="submit" loading={add.pending}>Add board</Button>
              {add.error && <p className="w-full text-sm text-red-600">{add.error}</p>}
            </form>
          )}
          <ul className="divide-y divide-zinc-200 rounded-xl border border-zinc-200 dark:divide-zinc-800 dark:border-zinc-800">
            {boards.map((b) => (
              <li key={b.id} className="flex flex-wrap items-center gap-3 px-4 py-2.5 text-sm">
                <span className={`flex-1 font-medium ${b.enabled ? "" : "opacity-50"}`}>{b.company}</span>
                <span className="text-xs text-zinc-500">{b.provider} · {b.token} · {b.job_count} jobs</span>
                {b.last_error && <Badge tone="error">error</Badge>}
                {admin && (
                  <>
                    <Button variant="ghost" onClick={() => act(() => api(`/boards/${b.id}`, { method: "PATCH", json: { enabled: !b.enabled } }), b.enabled ? `Paused ${b.company}.` : `Resumed ${b.company}.`)}>
                      {b.enabled ? "Pause" : "Resume"}
                    </Button>
                    <Button variant="ghost" className="text-red-600" onClick={() => window.confirm(`Remove ${b.company}?`) && act(() => api(`/boards/${b.id}`, { method: "DELETE" }), `Removed ${b.company}.`)}>
                      Remove
                    </Button>
                  </>
                )}
              </li>
            ))}
          </ul>
        </div>
      </Card>
    </div>
  );
}
