"use client";

import { useEffect, useState } from "react";

import { Alert, Badge, Card, Skeleton } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { timeAgo } from "@/lib/format";

type System = {
  metrics: {
    verified_users: number;
    active_last_7_days: number;
    students_with_an_application: number;
    applications_submitted: number;
    median_hours_to_first_application: number | null;
    match_feedback: { useful: number; not_useful: number };
  };
  services: Record<string, string>;
  worker: { heartbeat: string | null; queued: number | null };
  users: number;
  open_jobs: number;
  applications: Record<string, number>;
  email_failures_24h: number;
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
