"use client";

import { useEffect, useState } from "react";

import { TOPICS } from "@/components/features/feedback-prompt";

import { Alert, Badge, Card, Skeleton } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { timeAgo } from "@/lib/format";
import type { FeedbackSummary } from "@/lib/types";

type System = {
  metrics: {
    verified_users: number;
    active_last_7_days: number;
    students_with_an_application: number;
    applications_submitted: number;
    median_hours_to_first_application: number | null;
    match_feedback: { useful: number; not_useful: number };
  };
  http: {
    uptime_seconds: number;
    in_flight: number;
    requests_total: number;
    errors_4xx: number;
    errors_5xx: number;
    rate_limited_429: number;
    p95_ms: number | null;
    rss_mb: number;
    peak_rss_mb: number;
    top_routes: {
      method: string;
      path: string;
      requests: number;
      avg_ms: number;
      errors_5xx: number;
      rate_limited_429: number;
    }[];
  };
  services: Record<string, string>;
  worker: { heartbeat: string | null; queued: number | null; offload_heartbeat: string | null; offload_queued: number | null };
  users: number;
  open_jobs: number;
  applications: Record<string, number>;
  email_failures_24h: number;
  ai_usage?: Record<"today" | "yesterday", Record<string, Record<string, number>>>;
  recent_harvests: { source: string; status: string; found: number; new: number; at: string; error: string }[];
};

export default function SystemPage() {
  const [data, setData] = useState<System | null>(null);
  const [loadedAt, setLoadedAt] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const { user } = useAuth();
  const admin = !!user?.is_admin;

  useEffect(() => {
    if (!admin) return;
    const load = () =>
      api<System>("/admin/system")
        .then((d) => { setData(d); setLoadedAt(Date.now()); })
        .catch((err) => setError(errorMessage(err)));
    void load();
    const t = setInterval(load, 30_000);
    return () => clearInterval(t);
  }, [admin]);

  if (user && !admin) return <Alert tone="info">System health is only available to admins.</Alert>;
  if (error) return <Alert tone="error">{error}</Alert>;
  if (!data) {
    return (
      <div className="flex flex-col gap-6">
        <h1 className="text-2xl font-bold tracking-tight text-zinc-900 dark:text-white">System</h1>
        <div className="grid gap-4 sm:grid-cols-3">
          {[1, 2, 3, 4].map((i) => (
            <Skeleton key={i} className="h-24 rounded-2xl" />
          ))}
        </div>
        <Skeleton className="h-44 rounded-2xl" />
      </div>
    );
  }
  const beatAge = data.worker.heartbeat ? (loadedAt - new Date(data.worker.heartbeat).getTime()) / 1000 : null;
  const workerOk = beatAge !== null && beatAge < 180;
  const uptimeHours = (data.http.uptime_seconds / 3600).toFixed(1);

  return (
    <div className="flex flex-col gap-6">
      <h1 className="text-2xl font-bold tracking-tight text-zinc-900 dark:text-white">System</h1>
      <div>
        <h2 className="mb-2 text-sm font-semibold text-zinc-700 dark:text-zinc-300">Is it being used?</h2>
        <div className="grid gap-4 sm:grid-cols-3">
          <Card>
            <p className="text-sm text-zinc-500">Active in the last 7 days</p>
            <p className="text-2xl font-semibold">{data.metrics.active_last_7_days} <span className="text-sm font-normal text-zinc-500">of {data.metrics.verified_users} students</span></p>
          </Card>
          <Card>
            <p className="text-sm text-zinc-500">Students who applied</p>
            <p className="text-2xl font-semibold">{data.metrics.students_with_an_application} <span className="text-sm font-normal text-zinc-500">{data.metrics.applications_submitted} applications recorded</span></p>
          </Card>
          <Card>
            <p className="text-sm text-zinc-500">Sign-up to first application</p>
            <p className="text-2xl font-semibold">{data.metrics.median_hours_to_first_application === null ? "–" : `${data.metrics.median_hours_to_first_application} h`} <span className="text-sm font-normal text-zinc-500">median</span></p>
          </Card>
          <Card>
            <p className="text-sm text-zinc-500">&ldquo;Good match?&rdquo; answers</p>
            <p className="text-2xl font-semibold">{data.metrics.match_feedback.useful} yes <span className="text-sm font-normal text-zinc-500">{data.metrics.match_feedback.not_useful} no</span></p>
          </Card>
        </div>
      </div>
      <div className="grid gap-4 sm:grid-cols-3">
        {Object.entries(data.services).map(([name, state]) => (
          <Card key={name}><p className="text-sm text-zinc-500 capitalize">{name}</p><Badge tone={state === "ok" ? "success" : "error"}>{state}</Badge></Card>
        ))}
        <Card>
          <p className="text-sm text-zinc-500">Worker</p>
          <Badge tone={workerOk ? "success" : "error"}>{workerOk ? "running" : "not seen"}</Badge>
          <p className="mt-1 text-xs text-zinc-500">
            {data.worker.heartbeat ? `last seen ${Math.round(beatAge ?? 0)}s ago` : "no heartbeat yet"} · {data.worker.queued ?? "?"} queued
          </p>
        </Card>
        <Card>
          <p className="text-sm text-zinc-500">Offload worker</p>
          <Badge tone={data.worker.offload_heartbeat ? "success" : "neutral"}>
            {data.worker.offload_heartbeat ? "online" : "offline"}
          </Badge>
          <p className="mt-1 text-xs text-zinc-500">
            {data.worker.offload_heartbeat
              ? `takes harvests and signals · ${data.worker.offload_queued ?? "?"} queued`
              : "harvests run on this server"}
          </p>
        </Card>
      </div>
      {!workerOk && <Alert tone="warning">The background worker hasn&apos;t checked in recently. Jobs won&apos;t refresh and applications won&apos;t send until it&apos;s running (<code>docker compose logs worker</code>).</Alert>}
      {data.email_failures_24h > 0 && <Alert tone="warning">{data.email_failures_24h} email(s) failed in the last 24 hours.</Alert>}
      <Card title="Usage">
        <div className="grid gap-3 text-sm sm:grid-cols-3">
          <p><span className="text-2xl font-semibold">{data.users}</span><br />accounts</p>
          <p><span className="text-2xl font-semibold">{data.open_jobs.toLocaleString("en-IN")}</span><br />open jobs</p>
          <p><span className="text-2xl font-semibold">{data.applications.submitted ?? 0}</span><br />applications sent</p>
        </div>
      </Card>
      <Card title="Live server &amp; spike telemetry">
        <div className="grid gap-4 text-sm sm:grid-cols-5">
          <p>
            <span className="text-2xl font-semibold tabular-nums">{data.http.requests_total.toLocaleString("en-IN")}</span>
            <br />
            <span className="text-xs text-zinc-500">requests ({uptimeHours}h up)</span>
          </p>
          <p>
            <span className="text-2xl font-semibold tabular-nums">{data.http.p95_ms === null ? "–" : `${data.http.p95_ms} ms`}</span>
            <br />
            <span className="text-xs text-zinc-500">recent p95 ({data.http.in_flight} live)</span>
          </p>
          <p>
            <span className={`text-2xl font-semibold tabular-nums ${data.http.errors_5xx > 0 ? "text-red-600 dark:text-red-400" : ""}`}>
              {data.http.errors_5xx}
            </span>
            <br />
            <span className="text-xs text-zinc-500">5xx errors ({data.http.errors_4xx} 4xx)</span>
          </p>
          <p>
            <span className="text-2xl font-semibold tabular-nums">{data.http.rate_limited_429}</span>
            <br />
            <span className="text-xs text-zinc-500">rate limits (429)</span>
          </p>
          <p>
            <span className="text-2xl font-semibold tabular-nums">{data.http.rss_mb} MB</span>
            <br />
            <span className="text-xs text-zinc-500">API RSS (peak {data.http.peak_rss_mb} MB)</span>
          </p>
        </div>
        {data.http.top_routes.length > 0 && (
          <div className="mt-4 border-t border-separator pt-3">
            <p className="mb-2 text-xs font-medium text-zinc-500">Busiest endpoints since boot</p>
            <ul className="space-y-1 text-xs">
              {data.http.top_routes.map((r) => (
                <li key={`${r.method}:${r.path}`} className="flex flex-wrap items-center justify-between gap-2 font-mono">
                  <span className="text-zinc-700 dark:text-zinc-300">{r.method} {r.path}</span>
                  <span className="text-zinc-500 tabular-nums">
                    {r.requests} req · {r.avg_ms} ms avg
                    {r.rate_limited_429 > 0 ? ` · ${r.rate_limited_429} 429s` : ""}
                    {r.errors_5xx > 0 ? ` · ${r.errors_5xx} 5xx` : ""}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        )}
        <p className="mt-3 text-xs text-zinc-500">
          Zero-overhead in-process metrics. Point an external uptime ping at <code>/api/health/ready</code> or scrape internal <code>:8000/metrics</code> via SSH tunnel / Grafana Cloud without running heavy containers on this VM.
        </p>
      </Card>
      {data.ai_usage && <AiUsageCard usage={data.ai_usage} />}
      <FeedbackCard />
      <Card title="Recent job checks">
        <ul className="divide-y divide-separator text-sm">
          {data.recent_harvests.map((r, i) => (
            <li key={i} className="flex flex-wrap items-center gap-3 py-2">
              <span className="w-28 font-medium">{r.source}</span>
              <Badge tone={r.status === "ok" ? "success" : r.status === "partial" ? "warning" : "error"}>{r.status}</Badge>
              <span className="text-zinc-500">{r.found} found, {r.new} new · {timeAgo(r.at)}</span>
              {r.error && <span className="w-full text-xs text-amber-700 dark:text-amber-400">{r.error}</span>}
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}

/** Answers to the in-app question: what gets in students' way, and what to build next. */
function FeedbackCard() {
  const [data, setData] = useState<FeedbackSummary | null>(null);
  useEffect(() => {
    void api<FeedbackSummary>("/feedback").then(setData).catch(() => undefined);
  }, []);
  if (!data) return null;
  const total = Object.values(data.counts).reduce((a, b) => a + (b ?? 0), 0);
  const label = (topic: string) => TOPICS.find((t) => t.value === topic)?.label ?? topic;
  return (
    <Card title="Student feedback" description={`${total} ${total === 1 ? "answer" : "answers"} to "What gets in your way most?"`}>
      {total === 0 ? (
        <p className="text-sm text-zinc-500">No answers yet. Students are asked after their second day of use.</p>
      ) : (
        <>
          <ul className="flex flex-col gap-2">
            {TOPICS.filter((t) => data.counts[t.value]).map((t) => {
              const n = data.counts[t.value] ?? 0;
              return (
                <li key={t.value} className="flex items-center gap-3 text-sm">
                  <span className="w-56 shrink-0 text-zinc-700 dark:text-zinc-300">{t.label}</span>
                  <span className="h-2 flex-1 overflow-hidden rounded-full bg-fill-strong">
                    <span className="block h-full rounded-full bg-tint" style={{ width: `${(n / total) * 100}%` }} />
                  </span>
                  <span className="w-8 text-right text-zinc-500 tabular-nums">{n}</span>
                </li>
              );
            })}
          </ul>
          <ul className="mt-4 divide-y divide-separator border-t border-separator text-sm">
            {data.items.filter((f) => f.note).slice(0, 30).map((f) => (
              <li key={f.id} className="py-2.5">
                <p className="whitespace-pre-line text-zinc-800 dark:text-zinc-200">{f.note}</p>
                <p className="mt-1 text-xs text-zinc-500">
                  {label(f.topic)} · {f.email ?? "deleted account"}
                  {f.page ? ` · on ${f.page}` : ""} · {timeAgo(f.created_at)}
                </p>
              </li>
            ))}
          </ul>
        </>
      )}
    </Card>
  );
}

/** Calls on the server's shared AI keys: which free quota runs out, and how often every provider
 * failed at once (the only time a student is left without an answer). */
function AiUsageCard({ usage }: { usage: NonNullable<System["ai_usage"]> }) {
  const days = ["today", "yesterday"] as const;
  const providers = [...new Set(days.flatMap((d) => Object.keys(usage[d])))].filter((p) => p !== "all").sort();
  return (
    <Card title="Shared AI keys">
      {providers.length === 0 ? (
        <p className="text-sm text-zinc-500">No shared AI calls counted yet.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm tabular-nums">
            <thead className="text-left text-xs text-zinc-500">
              <tr>
                <th className="py-1 pr-3 font-medium">Provider</th>
                {days.map((d) => (
                  <th key={d} className="py-1 pr-3 font-medium capitalize">{d}: ok · quota · busy · error</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-separator">
              {providers.map((p) => (
                <tr key={p}>
                  <td className="py-1.5 pr-3 font-medium">{p}</td>
                  {days.map((d) => {
                    const c = usage[d][p] ?? {};
                    return (
                      <td key={d} className="py-1.5 pr-3">
                        {c.ok ?? 0} · <span className={c.quota ? "text-amber-600 dark:text-amber-400" : ""}>{c.quota ?? 0}</span> · {c.busy ?? 0} · {c.error ?? 0}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="mt-3 text-xs text-zinc-500">
        Every provider failed {usage.today.all?.failed ?? 0} time(s) today and {usage.yesterday.all?.failed ?? 0} yesterday. Only those reach a student; the rest were answered by the next provider.
      </p>
    </Card>
  );
}
