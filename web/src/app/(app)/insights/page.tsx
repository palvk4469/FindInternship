"use client";

import { useEffect, useState } from "react";

import { Alert, Badge, Button, Card, Skeleton, cx, useAction } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { timeAgo } from "@/lib/format";

type Day = { day: string; count: number };
type Insights = {
  generated_at: string;
  students: {
    total: number;
    verified: number;
    new_today: number;
    new_7d: number;
    new_30d: number;
    active_today: number;
    active_7d: number;
    active_30d: number;
    own_ai_key: number;
    own_mailbox: number;
    signups_by_day: Day[];
  };
  funnel: { step: string; students: number }[];
  help: { matches: number; tailored_resumes: number; applications_sent: number; outreach_sent: number; alerts_sent: number };
  outcomes: {
    interviews: number;
    offers: number;
    accepted: number;
    rejected: number;
    positive_replies: number;
    replies: number;
    offers_in_reviews: number;
  };
  jobs: {
    open: number;
    open_internships: number;
    companies: number;
    new_24h: number;
    new_7d: number;
    new_by_day: Day[];
    sources: {
      name: string;
      display_name: string;
      enabled: boolean;
      open_jobs: number;
      boards: number;
      last_success_at: string | null;
      paused_until: string | null;
      last_error: string;
    }[];
  };
  failures: {
    email_failures_24h: Record<string, number>;
    applications_failed_7d: { error: string; count: number }[];
    harvests_7d: { source: string; status: string; at: string; error: string }[];
    broken_boards: { provider: string; token: string; company: string; error: string }[];
    tailoring_without_ai_7d: number;
  };
  reviews: { count: number; average: number | null; outcomes: Record<string, number> };
  recent_signups: {
    email: string;
    joined: string;
    last_seen: string | null;
    verified: boolean;
    profile_confirmed: boolean;
    applications: number;
    is_admin: boolean;
  }[];
  admins: { current: string[]; configured: string[] };
};

const n = (x: number) => x.toLocaleString("en-IN");

function Stat({ label, value, sub }: { label: string; value: React.ReactNode; sub?: React.ReactNode }) {
  return (
    <div className="rounded-2xl border border-separator bg-fill p-4">
      <p className="text-xs text-label-3">{label}</p>
      <p className="mt-1 text-2xl font-semibold tabular-nums text-label">{value}</p>
      {sub && <p className="mt-0.5 text-xs text-label-3">{sub}</p>}
    </div>
  );
}

/** Thirty days as bars; hover a bar for its date and count. */
function Bars({ days, label }: { days: Day[]; label: string }) {
  const max = Math.max(1, ...days.map((d) => d.count));
  return (
    <div>
      <div className="flex h-24 items-end gap-[3px]" role="img" aria-label={label}>
        {days.map((d) => (
          <div
            key={d.day}
            title={`${d.day}: ${d.count}`}
            className={cx("flex-1 rounded-t-sm", d.count ? "bg-tint" : "bg-fill-strong")}
            style={{ height: `${Math.max(4, (d.count / max) * 100)}%` }}
          />
        ))}
      </div>
      <div className="mt-1 flex justify-between text-[11px] text-label-3">
        <span>{days[0]?.day.slice(5)}</span>
        <span>today</span>
      </div>
    </div>
  );
}

function Funnel({ steps }: { steps: Insights["funnel"] }) {
  const top = Math.max(1, steps[0]?.students ?? 1);
  return (
    <ol className="flex flex-col gap-2">
      {steps.map((s, i) => {
        const prev = i > 0 ? steps[i - 1].students : null;
        const kept = prev ? Math.round((100 * s.students) / prev) : null;
        return (
          <li key={s.step} className="grid grid-cols-[minmax(0,11rem)_1fr_auto] items-center gap-3 text-sm">
            <span className="truncate text-label-2">{s.step}</span>
            <div className="h-5 overflow-hidden rounded-md bg-fill-strong">
              <div className="h-full rounded-md bg-tint/80" style={{ width: `${(100 * s.students) / top}%` }} />
            </div>
            <span className="w-24 text-right tabular-nums text-label">
              {n(s.students)}
              {kept !== null && <span className="ml-1 text-xs text-label-3">{kept}%</span>}
            </span>
          </li>
        );
      })}
    </ol>
  );
}

/** Today's best new internships, ready to paste into the WhatsApp channel. */
function ChannelPost() {
  const [post, setPost] = useState<{ text: string; count: number } | null>(null);
  const [copied, setCopied] = useState(false);
  const act = useAction();
  const make = () => act.run(() => api<{ text: string; count: number }>("/admin/channel-post")).then((p) => p && setPost(p));
  const copy = () => {
    if (!post) return;
    void navigator.clipboard.writeText(post.text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };
  return (
    <Card
      title="Today's WhatsApp post"
      description="The best new paid internships in India from the last two days, one per company. Copy it into the channel."
    >
      <div className="flex flex-col gap-3">
        {act.error && <Alert tone="error">{act.error}</Alert>}
        {post && !post.count && <p className="text-sm text-label-2">Nothing new and paid in the last two days.</p>}
        {post && post.count > 0 && (
          <pre className="max-h-80 overflow-auto rounded-xl border border-separator bg-fill p-3 font-sans text-xs whitespace-pre-wrap text-label-2">
            {post.text}
          </pre>
        )}
        <div className="flex gap-2">
          <Button size="sm" variant={post ? "secondary" : "primary"} loading={act.pending} onClick={() => void make()}>
            {post ? "Make it again" : "Make today's post"}
          </Button>
          {post && post.count > 0 && (
            <Button size="sm" onClick={copy}>
              {copied ? "Copied" : `Copy ${post.count} internships`}
            </Button>
          )}
        </div>
      </div>
    </Card>
  );
}

export default function InsightsPage() {
  const { user } = useAuth();
  const admin = !!user?.is_admin;
  const [data, setData] = useState<Insights | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!admin) return;
    const load = () =>
      api<Insights>("/admin/insights")
        .then(setData)
        .catch((err) => setError(errorMessage(err)));
    void load();
    const t = setInterval(load, 60_000);
    return () => clearInterval(t);
  }, [admin]);

  if (user && !admin) return <Alert tone="info">Insights are only available to admins.</Alert>;
  if (error) return <Alert tone="error">{error}</Alert>;
  if (!data) {
    return (
      <div className="flex flex-col gap-6">
        <h1 className="text-2xl font-bold tracking-tight text-label">Insights</h1>
        <div className="grid gap-3 sm:grid-cols-4">
          {[1, 2, 3, 4].map((i) => (
            <Skeleton key={i} className="h-24 rounded-2xl" />
          ))}
        </div>
        <Skeleton className="h-64 rounded-3xl" />
      </div>
    );
  }

  const { students: s, outcomes: o, help: h, jobs: j, failures: f } = data;
  const emailFailures = Object.values(f.email_failures_24h).reduce((a, b) => a + b, 0);
  const sourceProblems = j.sources.filter((src) => src.enabled && (src.last_error || src.paused_until));

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h1 className="text-2xl font-bold tracking-tight text-label">Insights</h1>
        <p className="text-xs text-label-3">Updated {timeAgo(data.generated_at)} · refreshes every minute</p>
      </div>

      <ChannelPost />

      <section className="flex flex-col gap-3">
        <h2 className="text-sm font-semibold text-label-2">Students</h2>
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Stat label="Accounts" value={n(s.total)} sub={`${n(s.verified)} verified`} />
          <Stat label="New" value={n(s.new_today)} sub={`today · ${n(s.new_7d)} this week · ${n(s.new_30d)} in 30 days`} />
          <Stat label="Active today" value={n(s.active_today)} sub={`${n(s.active_7d)} this week · ${n(s.active_30d)} in 30 days`} />
          <Stat label="Set up their own" value={`${n(s.own_ai_key)} AI · ${n(s.own_mailbox)} email`} sub="keys and mailboxes" />
        </div>
        <Card title="Sign-ups, last 30 days">
          <Bars days={s.signups_by_day} label="Sign-ups per day for the last 30 days" />
        </Card>
      </section>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Where students drop off" description="Students who reached each step, and the share of the step before.">
          <Funnel steps={data.funnel} />
        </Card>
        <div className="flex flex-col gap-6">
          <Card title="What students got" description="Interviews and offers are what students mark on their applications.">
            <div className="grid grid-cols-2 gap-3">
              <Stat label="Offers" value={n(o.offers)} sub={`${n(o.accepted)} accepted · ${n(o.offers_in_reviews)} in reviews`} />
              <Stat label="Interviews" value={n(o.interviews)} />
              <Stat label="Positive replies" value={n(o.positive_replies)} sub={`${n(o.replies)} application replies in all`} />
              <Stat label="Rejections" value={n(o.rejected)} />
            </div>
          </Card>
          <Card title="What FindIntern did for them">
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
              <Stat label="Matches" value={n(h.matches)} />
              <Stat label="Tailored resumes" value={n(h.tailored_resumes)} />
              <Stat label="Applications sent" value={n(h.applications_sent)} />
              <Stat label="Outreach emails" value={n(h.outreach_sent)} />
              <Stat label="Alerts and digests" value={n(h.alerts_sent)} />
              <Stat
                label="Reviews"
                value={data.reviews.average === null ? "–" : `${data.reviews.average}★`}
                sub={`${n(data.reviews.count)} reviews`}
              />
            </div>
          </Card>
        </div>
      </div>

      <section className="flex flex-col gap-3">
        <h2 className="text-sm font-semibold text-label-2">Jobs</h2>
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Stat label="Open listings" value={n(j.open)} sub={`${n(j.open_internships)} internships`} />
          <Stat label="Companies hiring" value={n(j.companies)} />
          <Stat label="New in 24 hours" value={n(j.new_24h)} />
          <Stat label="New this week" value={n(j.new_7d)} />
        </div>
        <div className="grid gap-6 lg:grid-cols-2">
          <Card title="New listings, last 30 days">
            <Bars days={j.new_by_day} label="New listings per day for the last 30 days" />
          </Card>
          <Card title="Sources">
            <ul className="flex flex-col divide-y divide-separator text-sm">
              {j.sources.map((src) => (
                <li key={src.name} className="flex items-center gap-3 py-2">
                  <span className="min-w-0 flex-1 truncate text-label">{src.display_name}</span>
                  {src.boards > 0 && <span className="text-xs text-label-3">{src.boards} boards</span>}
                  <span className="w-16 text-right tabular-nums text-label-2">{n(src.open_jobs)}</span>
                  <Badge tone={!src.enabled ? "neutral" : src.paused_until || src.last_error ? "warning" : "success"}>
                    {!src.enabled ? "off" : src.paused_until ? "paused" : src.last_error ? "error" : "ok"}
                  </Badge>
                </li>
              ))}
            </ul>
          </Card>
        </div>
      </section>

      <Card title="What's failing" description="Fix these first: each one costs students jobs or replies.">
        <div className="flex flex-col gap-4 text-sm">
          {emailFailures === 0 && f.applications_failed_7d.length === 0 && f.harvests_7d.length === 0 &&
            f.broken_boards.length === 0 && sourceProblems.length === 0 && (
              <p className="text-label-2">Nothing is failing right now.</p>
            )}
          {emailFailures > 0 && (
            <Alert tone="warning">
              {emailFailures} email(s) failed in the last 24 hours:{" "}
              {Object.entries(f.email_failures_24h).map(([kind, count]) => `${kind} ${count}`).join(", ")}.
            </Alert>
          )}
          {sourceProblems.map((src) => (
            <Alert key={src.name} tone="warning">
              {src.display_name}: {src.paused_until ? `paused until ${new Date(src.paused_until).toLocaleString()}. ` : ""}
              {src.last_error}
            </Alert>
          ))}
          {f.applications_failed_7d.length > 0 && (
            <div>
              <p className="mb-1 font-medium text-label">Applications that failed this week</p>
              <ul className="flex flex-col gap-1 text-label-2">
                {f.applications_failed_7d.map((a) => (
                  <li key={a.error}>
                    <span className="tabular-nums text-label">{a.count}×</span> {a.error || "No error recorded"}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {f.harvests_7d.length > 0 && (
            <div>
              <p className="mb-1 font-medium text-label">Job checks with problems this week</p>
              <ul className="flex flex-col gap-1 text-label-2">
                {f.harvests_7d.map((r) => (
                  <li key={`${r.source}-${r.at}`} className="truncate">
                    <Badge tone={r.status === "partial" ? "warning" : "error"}>{r.status}</Badge> {r.source} ·{" "}
                    {timeAgo(r.at)} · {r.error}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {f.broken_boards.length > 0 && (
            <div>
              <p className="mb-1 font-medium text-label">Company boards that didn&apos;t load</p>
              <ul className="flex flex-col gap-1 text-label-2">
                {f.broken_boards.map((b) => (
                  <li key={`${b.provider}-${b.token}`} className="truncate">
                    {b.company} ({b.provider}/{b.token}): {b.error}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {f.tailoring_without_ai_7d > 0 && (
            <p className="text-label-2">
              {f.tailoring_without_ai_7d} resume(s) this week were tailored without AI (shared key busy or out of quota).
            </p>
          )}
        </div>
      </Card>

      <Card title="Latest sign-ups" description="To answer support requests. Counts only: no resumes or messages.">
        <div className="-mx-2 overflow-x-auto">
          <table className="w-full min-w-[36rem] text-left text-sm">
            <thead className="text-xs text-label-3">
              <tr>
                <th className="px-2 py-1.5 font-medium">Email</th>
                <th className="px-2 py-1.5 font-medium">Joined</th>
                <th className="px-2 py-1.5 font-medium">Last seen</th>
                <th className="px-2 py-1.5 font-medium">Setup</th>
                <th className="px-2 py-1.5 text-right font-medium">Applied</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-separator">
              {data.recent_signups.map((u) => (
                <tr key={u.email}>
                  <td className="max-w-[16rem] truncate px-2 py-1.5 text-label">
                    {u.email} {u.is_admin && <Badge tone="brand">admin</Badge>}
                  </td>
                  <td className="px-2 py-1.5 text-label-2">{timeAgo(u.joined)}</td>
                  <td className="px-2 py-1.5 text-label-2">{u.last_seen ? timeAgo(u.last_seen) : "–"}</td>
                  <td className="px-2 py-1.5">
                    <Badge tone={u.profile_confirmed ? "success" : u.verified ? "warning" : "neutral"}>
                      {u.profile_confirmed ? "profile ready" : u.verified ? "verified" : "not verified"}
                    </Badge>
                  </td>
                  <td className="px-2 py-1.5 text-right tabular-nums text-label">{u.applications}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Card title="Admins" description="Set by ADMIN_EMAIL (comma-separated) on the server. A change applies at that account's next sign-in.">
        <ul className="flex flex-wrap gap-2 text-sm">
          {data.admins.current.map((email) => (
            <li key={email}>
              <Badge tone="brand">{email}</Badge>
            </li>
          ))}
        </ul>
        {data.admins.configured.some((e) => !data.admins.current.includes(e)) && (
          <p className="mt-2 text-xs text-label-3">
            Listed but not admin yet (they need to sign in once):{" "}
            {data.admins.configured.filter((e) => !data.admins.current.includes(e)).join(", ")}
          </p>
        )}
      </Card>
    </div>
  );
}
