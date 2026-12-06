"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { BadgeCheck, CalendarDays, ExternalLink, Flame, Link2, RefreshCw, ShieldCheck, Target, Trash2, Trophy, UserPlus } from "lucide-react";

import { Alert, Badge, Button, Card, Input, Skeleton, useAction } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { timeAgo } from "@/lib/format";
import { PLATFORMS, type CodingProfile, type Contest, type Platform, type Practice, type TopicRow } from "@/lib/practice";

/** A year of activity as weeks of days, GitHub style. */
function Heatmap({ calendar }: { calendar: Practice["calendar"] }) {
  const weeks = useMemo(() => {
    if (!calendar.length) return [];
    const first = new Date(`${calendar[0].day}T00:00:00Z`).getUTCDay();
    const cells: ({ day: string; count: number } | null)[] = [...Array(first).fill(null), ...calendar];
    const out = [];
    for (let i = 0; i < cells.length; i += 7) out.push(cells.slice(i, i + 7));
    return out;
  }, [calendar]);
  const max = Math.max(1, ...calendar.map((c) => c.count));
  const level = (n: number) => (n === 0 ? 0 : Math.min(4, Math.ceil((n / max) * 4)));
  const shade = ["bg-fill-strong", "bg-tint/30", "bg-tint/55", "bg-tint/80", "bg-tint"];
  return (
    <div className="overflow-x-auto pb-1">
      <div className="flex w-max gap-[3px]" role="img" aria-label="Accepted solutions per day over the last year">
        {weeks.map((week, i) => (
          <div key={i} className="flex flex-col gap-[3px]">
            {week.map((c, j) =>
              c ? (
                <span key={c.day} title={`${c.count} accepted on ${c.day}`} className={`size-[10px] rounded-[3px] ${shade[level(c.count)]}`} />
              ) : (
                <span key={`x${j}`} className="size-[10px]" />
              ),
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

function Sparkline({ points }: { points: { rating: number | null }[] }) {
  const values = points.map((p) => p.rating).filter((v): v is number => v !== null);
  if (values.length < 2) return null;
  const lo = Math.min(...values);
  const hi = Math.max(...values);
  const span = hi - lo || 1;
  const d = values.map((v, i) => `${(i / (values.length - 1)) * 100},${28 - ((v - lo) / span) * 24}`).join(" ");
  return (
    <svg viewBox="0 0 100 30" preserveAspectRatio="none" className="h-8 w-full text-tint" aria-label={`Rating from ${values[0]} to ${values[values.length - 1]}`}>
      <polyline points={d} fill="none" stroke="currentColor" strokeWidth="2" vectorEffect="non-scaling-stroke" strokeLinejoin="round" />
    </svg>
  );
}

function GoalRing({ value, goal }: { value: number; goal: number | null }) {
  const pct = goal ? Math.min(1, value / goal) : 0;
  const r = 22;
  const c = 2 * Math.PI * r;
  return (
    <svg viewBox="0 0 56 56" className="size-14 -rotate-90" aria-hidden>
      <circle cx="28" cy="28" r={r} className="stroke-fill-strong" strokeWidth="6" fill="none" />
      <circle cx="28" cy="28" r={r} className="stroke-tint transition-[stroke-dashoffset] duration-700" strokeWidth="6" fill="none" strokeLinecap="round" strokeDasharray={c} strokeDashoffset={c * (1 - pct)} />
    </svg>
  );
}

function Verify({ p, onChange }: { p: CodingProfile; onChange: (p: CodingProfile) => void }) {
  const [steps, setSteps] = useState<string[] | null>(null);
  const act = useAction();
  if (p.verified) return <Badge tone="success"><BadgeCheck className="mr-1 inline size-3" />Verified</Badge>;
  if (p.platform === "leetcode") return <Badge tone="neutral">Verify with the extension</Badge>;
  return (
    <div className="flex flex-col gap-2">
      {steps ? (
        <ol className="list-decimal space-y-1 pl-5 text-xs text-label-2">
          {steps.map((s) => <li key={s}>{s}</li>)}
        </ol>
      ) : (
        <p className="text-xs text-label-2">Prove this handle is yours to add these numbers to your resume.</p>
      )}
      <div className="flex gap-2">
        {!steps ? (
          <Button size="sm" variant="secondary" icon={<ShieldCheck className="size-3.5" />} loading={act.pending}
            onClick={async () => {
              const res = await act.run(() => api<{ steps: string[] }>(`/coding/${p.platform}/verify/start`, { method: "POST" }));
              if (res) setSteps(res.steps);
            }}
          >
            Verify it&apos;s me
          </Button>
        ) : (
          <Button size="sm" loading={act.pending}
            onClick={async () => {
              const res = await act.run(() => api<CodingProfile>(`/coding/${p.platform}/verify/check`, { method: "POST" }));
              if (res) onChange(res);
            }}
          >
            Check
          </Button>
        )}
      </div>
      {act.error && <p className="text-xs text-red-500">{act.error}</p>}
    </div>
  );
}

function PlatformCard({ platform, profile, onChange, onRemove }: {
  platform: (typeof PLATFORMS)[number];
  profile: CodingProfile | undefined;
  onChange: (p: CodingProfile) => void;
  onRemove: () => void;
}) {
  const [handle, setHandle] = useState("");
  const [fact, setFact] = useState<string | null>(null);
  const act = useAction();
  const extensionOnly = platform.key === "leetcode" && (!profile || !profile.server_sync);

  const header = (
    <div className="flex items-center gap-2.5">
      <span className={`flex size-8 items-center justify-center rounded-xl text-sm font-bold text-white ${platform.tile}`}>{platform.name[0]}</span>
      <div className="min-w-0 flex-1">
        <h3 className="font-semibold text-label">{platform.name}</h3>
        {profile && (
          <a href={profile.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-xs text-tint hover:underline">
            {profile.handle} <ExternalLink className="size-3" />
          </a>
        )}
      </div>
    </div>
  );

  if (!profile) {
    return (
      <div className="flex flex-col gap-4 rounded-3xl border glass p-5">
        {header}
        {extensionOnly ? (
          <div className="flex flex-col gap-2 text-sm text-label-2">
            <p>LeetCode has no public API. Open your LeetCode profile while signed in and click <strong>Save my LeetCode stats</strong> in the FindIntern extension.</p>
            <Link href="/settings#extension" className="inline-flex w-fit items-center gap-1 text-tint hover:underline">Set up the extension <ExternalLink className="size-3" /></Link>
          </div>
        ) : (
          <form
            className="flex items-end gap-2"
            onSubmit={async (e) => {
              e.preventDefault();
              const res = await act.run(() => api<CodingProfile>(`/coding/${platform.key}`, { method: "PUT", json: { handle: handle.trim() } }));
              if (res) onChange(res);
            }}
          >
            <div className="flex-1"><Input label="Handle" required value={handle} onChange={(e) => setHandle(e.target.value)} placeholder={platform.hint} /></div>
            <Button type="submit" icon={<Link2 className="size-3.5" />} loading={act.pending}>Link</Button>
          </form>
        )}
        {act.error && <Alert tone="error">{act.error}</Alert>}
      </div>
    );
  }

  const order = ["800-1199", "1200-1599", "1600-1999", "2000+", "Easy", "Medium", "Hard", "ABC", "ARC", "AGC"];
  const rankOf = (k: string) => (order.includes(k) ? order.indexOf(k) : order.length);
  const buckets = Object.entries(profile.solved_by).filter(([, n]) => n > 0).sort(([a], [b]) => rankOf(a) - rankOf(b));
  const total = buckets.reduce((s, [, n]) => s + n, 0) || 1;
  return (
    <div className="flex flex-col gap-4 rounded-3xl border glass p-5">
      {header}
      {!profile.synced_at ? (
        <p className="text-sm text-label-2">Reading your stats… this takes a minute.</p>
      ) : (
        <>
          <div className="grid grid-cols-3 gap-3">
            <div><div className="text-[11px] font-medium text-label-3">Rating</div><div className="text-xl font-bold tabular-nums text-label">{profile.rating ?? "–"}</div></div>
            <div><div className="text-[11px] font-medium text-label-3">{platform.key === "leetcode" ? "Best" : "Max"}</div><div className="text-xl font-bold tabular-nums text-label">{profile.max_rating ?? "–"}</div></div>
            <div><div className="text-[11px] font-medium text-label-3">Solved</div><div className="text-xl font-bold tabular-nums text-label">{profile.solved_total}</div></div>
          </div>
          {profile.rank && <p className="-mt-2 text-xs text-label-2">{profile.rank.charAt(0).toUpperCase() + profile.rank.slice(1)}{profile.contests ? ` · ${profile.contests} contests` : ""}</p>}
          <Sparkline points={profile.trend} />
          {buckets.length > 0 && (
            <div>
              <div className="flex h-2 overflow-hidden rounded-full bg-fill-strong">
                {buckets.map(([k, n], i) => (
                  <span key={k} style={{ width: `${(n / total) * 100}%`, opacity: 1 - i * 0.18 }} className="bg-tint" />
                ))}
              </div>
              <div className="mt-1.5 flex flex-wrap gap-x-3 text-[11px] text-label-2">
                {buckets.map(([k, n]) => <span key={k}>{k}: <span className="tabular-nums">{n}</span></span>)}
              </div>
            </div>
          )}
        </>
      )}
      {profile.sync_error && <Alert tone="warning">{profile.sync_error}</Alert>}
      <Verify p={profile} onChange={onChange} />
      {profile.verified && profile.resume_line && (
        <div className="rounded-2xl border border-separator p-3 text-xs">
          <p className="text-label-2">For your resume:</p>
          <p className="mt-1 font-medium text-label">{profile.resume_line}</p>
          {fact ? (
            <p className="mt-2 text-emerald-600 dark:text-emerald-400">{fact} <Link href="/profile" className="font-medium underline">Open Profile</Link></p>
          ) : (
            <Button size="sm" variant="secondary" className="mt-2" icon={<UserPlus className="size-3.5" />} loading={act.pending}
              onClick={async () => {
                const res = await act.run(() => api<{ message: string }>(`/coding/${platform.key}/fact`, { method: "POST" }));
                if (res) setFact(res.message);
              }}
            >
              Add to my profile
            </Button>
          )}
        </div>
      )}
      <div className="mt-auto flex flex-wrap items-center gap-2 border-t border-separator pt-3 text-xs text-label-3">
        <span>{profile.synced_at ? `Updated ${timeAgo(profile.synced_at)}` : ""}{profile.source === "extension" ? " · from the extension" : ""}</span>
        <span className="ml-auto flex gap-1">
          {profile.server_sync && (
            <Button size="sm" variant="ghost" icon={<RefreshCw className="size-3.5" />}
              onClick={async () => {
                const res = await act.run(() => api<CodingProfile>(`/coding/${platform.key}/sync`, { method: "POST" }));
                if (res) onChange(res);
              }}
            >
              Sync
            </Button>
          )}
          <Button size="sm" variant="ghost" icon={<Trash2 className="size-3.5" />} aria-label={`Unlink ${platform.name}`}
            onClick={async () => {
              await act.run(() => api(`/coding/${platform.key}`, { method: "DELETE" }));
              onRemove();
            }}
          />
        </span>
      </div>
      {act.error && <p className="text-xs text-red-500">{act.error}</p>}
    </div>
  );
}

function Topics({ topics }: { topics: TopicRow[] }) {
  const max = Math.max(1, ...topics.map((t) => t.solved));
  return (
    <ul className="flex flex-col gap-3">
      {topics.map((t) => (
        <li key={t.key} className="text-sm">
          <div className="flex items-center justify-between gap-2">
            <span className="font-medium text-label">{t.label}</span>
            <span className="flex items-center gap-2">
              {t.weak && <Badge tone="warning">Practise next</Badge>}
              <span className="tabular-nums text-xs text-label-2">{t.solved}</span>
            </span>
          </div>
          <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-fill-strong">
            <span className={`block h-full rounded-full ${t.weak ? "bg-amber-500" : "bg-tint"}`} style={{ width: `${(t.solved / max) * 100}%` }} />
          </div>
          {t.weak && (
            <div className="mt-1.5 flex flex-wrap gap-x-3 text-xs">
              {t.links.map((l) => (
                <a key={l.url} href={l.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-tint hover:underline">
                  {l.label} <ExternalLink className="size-3" />
                </a>
              ))}
            </div>
          )}
        </li>
      ))}
    </ul>
  );
}

export function PracticeDashboard() {
  const [data, setData] = useState<Practice | null>(null);
  const [contests, setContests] = useState<Contest[]>([]);
  const [goal, setGoal] = useState("");
  const [error, setError] = useState<string | null>(null);
  const saveGoal = useAction();

  const load = useCallback(async () => {
    try {
      const d = await api<Practice>("/coding");
      setData(d);
      setGoal(d.goal ? String(d.goal) : "");
    } catch (err) {
      setError(errorMessage(err));
    }
  }, []);
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load();
    void api<Contest[]>("/coding/contests").then(setContests).catch(() => setContests([]));
  }, [load]);
  // A just-linked handle is read in the background: look again shortly.
  useEffect(() => {
    if (!data?.profiles.some((p) => !p.synced_at && p.server_sync)) return;
    const t = setTimeout(() => void load(), 8000);
    return () => clearTimeout(t);
  }, [data, load]);

  const byPlatform = (k: Platform) => data?.profiles.find((p) => p.platform === k);
  const linked = data ? data.profiles.length > 0 : false;

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-label">Practice</h1>
        <p className="mt-1 max-w-2xl text-sm text-label-2">
          Link Codeforces, AtCoder and LeetCode to follow your progress in one place, see which interview topics to practise next,
          and, once you prove a handle is yours, add your stats to your resume. Only numbers the platforms report are used.
        </p>
      </div>
      {error && <Alert tone="error">{error}</Alert>}
      {data === null ? (
        <Skeleton className="h-64" />
      ) : (
        <>
          {linked && (
            <div className="grid gap-3 sm:grid-cols-3">
              <div className="flex items-center gap-4 rounded-3xl border glass p-4 sm:p-5">
                <div className="relative">
                  <GoalRing value={data.this_week} goal={data.goal} />
                  <Target className="absolute inset-0 m-auto size-4 text-tint" />
                </div>
                <div className="min-w-0 flex-1">
                  <div className="text-[13px] font-semibold text-label-2">This week</div>
                  <div className="text-2xl font-bold tabular-nums text-label">{data.this_week}{data.goal ? <span className="text-base font-medium text-label-2"> / {data.goal}</span> : null}</div>
                  <form
                    className="mt-1 flex items-center gap-1.5 text-xs text-label-2"
                    onSubmit={async (e) => {
                      e.preventDefault();
                      const res = await saveGoal.run(() => api<{ weekly_solve_goal: number | null }>("/coding/goal", { method: "PUT", json: { weekly_solve_goal: goal ? Number(goal) : null } }));
                      if (res) setData({ ...data, goal: res.weekly_solve_goal });
                    }}
                  >
                    Goal
                    <input type="number" min={1} max={200} value={goal} onChange={(e) => setGoal(e.target.value)} className="field w-14 rounded-lg border px-1.5 py-0.5 text-xs" aria-label="Weekly goal" />
                    <button type="submit" className="text-tint hover:underline">Save</button>
                  </form>
                </div>
              </div>
              <div className="flex items-center gap-3 rounded-3xl border glass p-4 sm:p-5">
                <span className="flex size-9 items-center justify-center rounded-full bg-orange-500/15 text-orange-500"><Flame className="size-4.5" /></span>
                <div><div className="text-[13px] font-semibold text-label-2">Streak</div><div className="text-2xl font-bold tabular-nums text-label">{data.streak} <span className="text-base font-medium text-label-2">{data.streak === 1 ? "day" : "days"}</span></div></div>
              </div>
              <div className="flex items-center gap-3 rounded-3xl border glass p-4 sm:p-5">
                <span className="flex size-9 items-center justify-center rounded-full bg-emerald-500/15 text-emerald-500"><CalendarDays className="size-4.5" /></span>
                <div><div className="text-[13px] font-semibold text-label-2">Active days</div><div className="text-2xl font-bold tabular-nums text-label">{data.active_days} <span className="text-base font-medium text-label-2">this year</span></div></div>
              </div>
            </div>
          )}
          {linked && (
            <Card title="Your year" description="Accepted solutions per day, across linked platforms.">
              <Heatmap calendar={data.calendar} />
            </Card>
          )}
          <div className="grid gap-4 lg:grid-cols-3">
            {PLATFORMS.map((p) => (
              <PlatformCard
                key={p.key}
                platform={p}
                profile={byPlatform(p.key)}
                onChange={(next) => setData((d) => (d ? { ...d, profiles: [...d.profiles.filter((x) => x.platform !== next.platform), next] } : d))}
                onRemove={() => void load()}
              />
            ))}
          </div>
          <div className="grid gap-4 lg:grid-cols-[1fr_340px]">
            {data.topics.length > 0 ? (
              <Card title="Interview topics" description="Problems solved per core topic on Codeforces and LeetCode. Start with the weakest.">
                <Topics topics={data.topics} />
              </Card>
            ) : (
              <Card title="Interview topics">
                <p className="text-sm text-label-2">Link Codeforces or LeetCode to see which topics to practise next.</p>
              </Card>
            )}
            <Card title="Upcoming contests" icon={<Trophy className="size-5 text-zinc-500" />}>
              <ul className="flex flex-col gap-3 text-sm">
                {contests.map((c) => (
                  <li key={c.url}>
                    <a href={c.url} target="_blank" rel="noreferrer" className="font-medium text-label hover:underline">{c.name}</a>
                    <div className="text-xs text-label-2">
                      {new Date(c.start).toLocaleString(undefined, { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })} · {Math.round(c.duration_minutes / 60 * 10) / 10} h
                    </div>
                  </li>
                ))}
                <li className="flex flex-wrap gap-x-3 border-t border-separator pt-3 text-xs">
                  <a href="https://atcoder.jp/contests/" target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-tint hover:underline">AtCoder contests <ExternalLink className="size-3" /></a>
                  <a href="https://leetcode.com/contest/" target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-tint hover:underline">LeetCode contests <ExternalLink className="size-3" /></a>
                </li>
              </ul>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
