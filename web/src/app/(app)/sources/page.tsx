"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Building2,
  Check,
  ExternalLink,
  Lightbulb,
  X,
  Plus,
  Power,
  RefreshCw,
  Trash2,
} from "lucide-react";

import { Alert, Badge, Button, Card, Input, Select, Skeleton, useAction } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { timeAgo } from "@/lib/format";
import type { CompanyBoard, Message, Source, Suggestion } from "@/lib/types";

const TOKEN_HINTS: Record<CompanyBoard["provider"], string> = {
  greenhouse: "boards.greenhouse.io/stripe → stripe",
  lever: "jobs.lever.co/cred → cred",
  ashby: "jobs.ashbyhq.com/linear → linear",
  smartrecruiters: "jobs.smartrecruiters.com/Freshworks → Freshworks (case-sensitive)",
  recruitee: "acme.recruitee.com → acme",
  workable: "apply.workable.com/huggingface → huggingface",
  breezy: "acme.breezy.hr → acme",
};

const STATUS_TONE: Record<string, "success" | "warning" | "error" | "neutral"> = {
  ok: "success",
  partial: "warning",
  failed: "error",
  blocked: "error",
  running: "neutral",
};

export default function SourcesPage() {
  const { user } = useAuth();
  const admin = !!user?.is_admin;
  const [sources, setSources] = useState<Source[]>([]);
  const [boards, setBoards] = useState<CompanyBoard[]>([]);
  const [suggestions, setSuggestions] = useState<Suggestion[]>([]);
  const [notice, setNotice] = useState<{ tone: "success" | "error"; text: string } | null>(null);
  const [provider, setProvider] = useState<CompanyBoard["provider"]>("greenhouse");
  const [token, setToken] = useState("");
  const [link, setLink] = useState("");
  const add = useAction();

  const reload = useCallback(async () => {
    const [s, b] = await Promise.all([api<Source[]>("/sources"), api<CompanyBoard[]>("/boards")]);
    setSources(s);
    setBoards(b);
    if (admin) setSuggestions(await api<Suggestion[]>("/suggestions"));
  }, [admin]);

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
        <h1 className="text-2xl font-bold tracking-tight text-zinc-900 dark:text-white">
          Job sources
        </h1>
        <p className="mt-1 text-sm text-zinc-500">
          Where FindIntern finds openings. Each site is checked every 6 to 12 hours, at a polite pace and within its rules.
          {!admin && " Only administrators can run checks or change boards."}
        </p>
      </div>

      {notice && <Alert tone={notice.tone}>{notice.text}</Alert>}

      <div className="grid gap-4 md:grid-cols-2">
        {sources.length === 0 && !notice ? (
          [1, 2, 3, 4].map((i) => (
            <div key={i} className="flex flex-col gap-3 rounded-2xl border glass p-5">
              <div className="flex items-start justify-between">
                <Skeleton className="h-5 w-1/3" />
                <Skeleton className="h-5 w-16 rounded-full" />
              </div>
              <Skeleton className="h-4 w-2/3" />
              <Skeleton className="h-10 rounded-xl" />
            </div>
          ))
        ) : (
          sources.map((s) => (
            <Card key={s.name}>
            <div className="flex flex-col gap-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <a
                    href={s.homepage}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 font-semibold text-zinc-900 hover:underline dark:text-white"
                  >
                    <span>{s.display_name}</span>
                    <ExternalLink className="size-3 text-zinc-400" />
                  </a>
                  <p className="tabular-nums text-xs text-zinc-500 mt-0.5">
                    {s.open_jobs.toLocaleString("en-IN")} open jobs tracked
                  </p>
                </div>
                {!s.enabled ? (
                  <Badge tone="neutral">Disabled</Badge>
                ) : s.last_run ? (
                  <Badge tone={STATUS_TONE[s.last_run.status] ?? "neutral"}>
                    {s.last_run.status}
                  </Badge>
                ) : (
                  <Badge tone="neutral">Pending</Badge>
                )}
              </div>

              <p className="text-xs text-zinc-500 leading-relaxed">{s.terms_note}</p>

              <div className="rounded-xl border border-separator bg-fill p-2.5 text-[11px] text-zinc-500">
                <p>
                  {s.last_run_at ? `Last run ${timeAgo(s.last_run_at)}` : "Never run"}
                  {s.last_run &&
                    ` · ${s.last_run.new} new, ${s.last_run.duplicates} duplicates merged, ${s.last_run.closed} closed`}
                </p>
              </div>

              {s.last_error && <Alert tone="warning">{s.last_error}</Alert>}
              {s.paused_until && new Date(s.paused_until) > new Date() && (
                <p className="text-xs text-amber-600 dark:text-amber-400">
                  Rate-limited cooldown: paused until {new Date(s.paused_until).toLocaleTimeString()}.
                </p>
              )}

              {admin && (
                <div className="flex items-center gap-2 border-t border-separator pt-3">
                  <Button
                    size="sm"
                    variant="secondary"
                    disabled={!s.enabled}
                    icon={<RefreshCw className="size-3" />}
                    onClick={() => act(() => api<Message>(`/sources/${s.name}/run`, { method: "POST" }))}
                  >
                    Check now
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    icon={<Power className="size-3" />}
                    onClick={() =>
                      act(() =>
                        api<Message>(`/sources/${s.name}`, {
                          method: "PATCH",
                          json: { enabled: !s.enabled },
                        }),
                      )
                    }
                  >
                    {s.enabled ? "Disable" : "Enable"}
                  </Button>
                </div>
              )}
            </div>
          </Card>
        )))}
      </div>

      {/* Company Career Boards */}
      <Card
        title="Company career boards"
        description="Company job boards on Greenhouse, Lever, Ashby, SmartRecruiters and Recruitee, read through their public APIs. Paste a careers link, or pick the provider and type the board name from its address."
        icon={<Building2 className="size-5 text-zinc-500" />}
      >
        <div className="flex flex-col gap-5">
          {admin && (
            <form
              className="flex flex-wrap items-end gap-3 rounded-xl border border-separator bg-fill p-4"
              onSubmit={async (e) => {
                e.preventDefault();
                const board = await add.run(() =>
                  api<CompanyBoard>("/boards", { json: { provider, token: token.trim() } }),
                );
                if (board) {
                  setToken("");
                  setLink("");
                  setNotice({
                    tone: "success",
                    text: `Added ${board.company} (${board.job_count} open positions). Fetching its listings now.`,
                  });
                  await reload();
                }
              }}
            >
              <div className="w-full">
                <Input
                  label="Paste a careers link (optional)"
                  value={link}
                  onChange={(e) => setLink(e.target.value)}
                  onBlur={async () => {
                    if (!link.trim()) return;
                    try {
                      const hit = await api<{ provider: CompanyBoard["provider"]; token: string }>("/boards/detect", { query: { url: link.trim() } });
                      setProvider(hit.provider);
                      setToken(hit.token);
                      add.setError(null);
                    } catch (err) {
                      add.setError(errorMessage(err));
                    }
                  }}
                  placeholder="e.g. https://jobs.lever.co/cred or https://boards.greenhouse.io/groww"
                />
              </div>
              <div className="w-40">
                <Select
                  label="Provider"
                  value={provider}
                  onChange={(e) => setProvider(e.target.value as CompanyBoard["provider"])}
                >
                  <option value="greenhouse">Greenhouse</option>
                  <option value="lever">Lever</option>
                  <option value="ashby">Ashby</option>
                  <option value="smartrecruiters">SmartRecruiters</option>
                  <option value="recruitee">Recruitee</option>
                  <option value="workable">Workable</option>
                  <option value="breezy">Breezy HR</option>
                </Select>
              </div>
              <div className="flex-1 min-w-48">
                <Input
                  label="Board token"
                  required
                  value={token}
                  onChange={(e) => setToken(e.target.value)}
                  placeholder="e.g. cred"
                  hint={TOKEN_HINTS[provider]}
                />
              </div>
              <Button type="submit" loading={add.pending} icon={<Plus className="size-4" />}>
                Add Board
              </Button>
              {add.error && <p className="w-full text-xs text-red-500">{add.error}</p>}
            </form>
          )}

          {boards.length === 0 ? (
            <div className="rounded-xl border border-dashed border-separator p-6 text-center text-xs text-zinc-500 dark:text-zinc-400">
              {admin ? "No company boards yet. Add a token above to follow a company directly." : "No company boards have been added yet."}
            </div>
          ) : (
            <ul className="divide-y divide-zinc-100 rounded-xl border glass text-xs dark:divide-zinc-800">
              {boards.map((b) => (
                <li key={b.id} className="flex flex-wrap items-center justify-between gap-3 p-3.5">
                  <div className="flex items-center gap-3">
                    <div className="flex size-7 items-center justify-center rounded-lg bg-fill-strong font-bold text-[10px] text-zinc-600 dark:text-zinc-300">
                      {b.provider.charAt(0).toUpperCase()}
                    </div>
                    <div>
                      <span className={`font-semibold text-zinc-900 dark:text-white ${b.enabled ? "" : "opacity-40"}`}>
                        {b.company}
                      </span>
                      <p className="text-[11px] text-zinc-400">
                        {b.provider} · token: <code>{b.token}</code> · {b.job_count} positions
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    {b.last_error && <Badge tone="error">Error</Badge>}
                    {admin && (
                      <>
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() =>
                            act(
                              () => api(`/boards/${b.id}`, { method: "PATCH", json: { enabled: !b.enabled } }),
                              b.enabled ? `Paused ${b.company}.` : `Resumed ${b.company}.`,
                            )
                          }
                        >
                          {b.enabled ? "Pause" : "Resume"}
                        </Button>
                        <button
                          type="button"
                          aria-label="Remove board"
                          className="rounded-lg p-1 text-zinc-400 hover:text-red-600"
                          onClick={() =>
                            window.confirm(`Remove ${b.company} board?`) &&
                            act(() => api(`/boards/${b.id}`, { method: "DELETE" }), `Removed ${b.company}.`)
                          }
                        >
                          <Trash2 className="size-3.5" />
                        </button>
                      </>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      </Card>

      {admin && suggestions.length > 0 && (
        <Card
          title="Boards to review"
          description="Companies students asked for, and boards FindIntern found in listings' links. Each is checked for a public job board; press Track to follow it, or add one by hand above."
          icon={<Lightbulb className="size-5 text-zinc-500" />}
        >
          <ul className="divide-y divide-zinc-100 rounded-xl border glass text-xs dark:divide-zinc-800">
            {suggestions.map((s) => (
              <li key={s.id} className={`flex flex-wrap items-center gap-3 p-3.5 ${s.status === "new" ? "" : "opacity-50"}`}>
                <div className="min-w-0 flex-1">
                  <span className="font-semibold text-zinc-900 dark:text-white">{s.company}</span>
                  <p className="text-[11px] text-zinc-400">
                    {s.origin === "discovered" ? "Found in listings" : `${s.votes} ${s.votes === 1 ? "student" : "students"}`} · {timeAgo(s.created_at)}
                    {s.url && (
                      <>
                        {" · "}
                        <a href={s.url} target="_blank" rel="noreferrer" className="underline">
                          careers page
                        </a>
                      </>
                    )}
                  </p>
                  {s.provider ? (
                    <p className="mt-1 text-[11px] text-zinc-500">
                      {s.provider}: <code>{s.token}</code> · {s.job_count} open · {s.student_count} for students · {s.india_count} in India
                    </p>
                  ) : s.check_error ? (
                    <p className="mt-1 text-[11px] text-amber-600 dark:text-amber-400">{s.check_error}</p>
                  ) : !s.checked_at ? (
                    <p className="mt-1 text-[11px] text-zinc-400">Looking for its job board…</p>
                  ) : null}
                </div>
                {s.tracked && <Badge tone="success">Already tracked</Badge>}
                {s.status !== "new" ? (
                  <Badge tone="neutral">{s.status === "added" ? "Added" : "Dismissed"}</Badge>
                ) : (
                  <>
                    <Button
                      size="sm"
                      variant="ghost"
                      icon={<Check className="size-3.5" />}
                      onClick={() =>
                        act(
                          () => api(`/suggestions/${s.id}`, { method: "PATCH", json: { status: "added" } }),
                          s.provider ? `Tracking ${s.company}. Fetching its listings now.` : `Marked ${s.company} as added.`,
                        )
                      }
                    >
                      {s.provider && !s.tracked ? "Track" : "Mark added"}
                    </Button>
                    {!s.provider && (
                      <Button size="sm" variant="ghost" onClick={() => act(() => api(`/suggestions/${s.id}/check`, { method: "POST" }), `Checking ${s.company} again.`)}>
                        Check again
                      </Button>
                    )}
                    <Button
                      size="sm"
                      variant="ghost"
                      icon={<X className="size-3.5" />}
                      onClick={() => act(() => api(`/suggestions/${s.id}`, { method: "PATCH", json: { status: "dismissed" } }), `Dismissed ${s.company}.`)}
                    >
                      Dismiss
                    </Button>
                  </>
                )}
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  );
}
