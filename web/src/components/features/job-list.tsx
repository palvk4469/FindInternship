"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowUpRight,
  Briefcase,
  ChevronDown,
  Clock,
  Flame,
  LayoutGrid,
  List,
  MapPin,
  Sparkle,
  Wallet,
} from "lucide-react";

import { EffortBadge } from "@/components/features/effort-badge";
import { SignalChip } from "@/components/features/signal-chip";
import { Badge, Skeleton, cx } from "@/components/ui";
import { FLAG_LABELS, SOURCE_NAMES, formatPay, safeHref, timeAgo } from "@/lib/format";
import type { Job } from "@/lib/types";

export type Layout = "grid" | "list";

const WORKPLACE: Record<string, string> = { remote: "Remote", hybrid: "Hybrid", onsite: "On-site", unknown: "" };
export const JOB_TYPES: Record<string, string> = {
  internship: "Internship",
  full_time: "Full-time",
  part_time: "Part-time",
  contract: "Contract",
};

const DAY = 86_400_000;

/** Grid or list, remembered on this device. */
export function useLayout(key: string): [Layout, (l: Layout) => void] {
  const [layout, setLayout] = useState<Layout>("grid");
  useEffect(() => {
    const saved = window.localStorage.getItem(key);
    // localStorage exists only after mounting.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (saved === "grid" || saved === "list") setLayout(saved);
  }, [key]);
  return [
    layout,
    (l: Layout) => {
      setLayout(l);
      window.localStorage.setItem(key, l);
    },
  ];
}

/** A select without a visible label, sized to sit in a toolbar row. */
export function ToolbarSelect({
  label,
  className,
  children,
  ...rest
}: { label: string } & React.SelectHTMLAttributes<HTMLSelectElement>) {
  const active = rest.value !== "" && rest.value !== undefined;
  return (
    <div className={cx("relative shrink-0", className)}>
      <select
        aria-label={label}
        title={label}
        className={cx(
          "field h-9 w-full appearance-none rounded-full border pr-8 pl-3.5 text-[13px] font-medium outline-none",
          active ? "text-label" : "text-label-2",
        )}
        {...rest}
      >
        {children}
      </select>
      <ChevronDown className="pointer-events-none absolute top-1/2 right-3 size-3.5 -translate-y-1/2 text-label-3" />
    </div>
  );
}

/** An on/off filter shown as a pill. */
export function ToolbarToggle({ label, checked, onChange }: { label: string; checked: boolean; onChange: (v: boolean) => void }) {
  return (
    <button
      type="button"
      aria-pressed={checked}
      onClick={() => onChange(!checked)}
      className={cx(
        "pressable h-9 shrink-0 rounded-full border px-3.5 text-[13px] font-medium transition-colors",
        checked
          ? "border-transparent bg-tint/12 text-tint dark:bg-tint/20"
          : "field text-label-2 hover:text-label",
      )}
    >
      {label}
    </button>
  );
}

/** Segmented control for short choices, such as how recently a job was posted. */
export function Segmented<T extends string>({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: readonly { value: T; label: string }[];
  value: T;
  onChange: (v: T) => void;
}) {
  return (
    <div role="radiogroup" aria-label={label} className="flex max-w-full overflow-x-auto rounded-full bg-fill-strong p-1 [scrollbar-width:none]">
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          role="radio"
          aria-checked={value === o.value}
          onClick={() => onChange(o.value)}
          className={cx(
            "h-7 shrink-0 rounded-full px-3 text-[12.5px] font-medium whitespace-nowrap transition-all duration-200",
            value === o.value
              ? "bg-white text-label shadow-[0_1px_3px_rgb(0_0_0/0.12)] dark:bg-zinc-700"
              : "text-label-2 hover:text-label",
          )}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

export const POSTED_PILLS = [
  { value: "1", label: "24 hours" },
  { value: "7", label: "7 days" },
  { value: "30", label: "30 days" },
  { value: "90", label: "90 days" },
  { value: "", label: "All" },
] as const;

export function LayoutToggle({ layout, onChange }: { layout: Layout; onChange: (l: Layout) => void }) {
  return (
    <div role="radiogroup" aria-label="Layout" className="hidden rounded-full bg-fill-strong p-1 md:flex">
      {(
        [
          ["grid", LayoutGrid, "Grid"],
          ["list", List, "List"],
        ] as const
      ).map(([value, Icon, name]) => (
        <button
          key={value}
          type="button"
          role="radio"
          aria-checked={layout === value}
          aria-label={name}
          title={name}
          onClick={() => onChange(value)}
          className={cx(
            "flex size-7 items-center justify-center rounded-full transition-all",
            layout === value ? "bg-white text-label shadow-[0_1px_3px_rgb(0_0_0/0.12)] dark:bg-zinc-700" : "text-label-3 hover:text-label",
          )}
        >
          <Icon className="size-3.5" />
        </button>
      ))}
    </div>
  );
}

const MARK_COLORS = [
  "from-indigo-500 to-violet-500",
  "from-sky-500 to-cyan-500",
  "from-emerald-500 to-teal-500",
  "from-amber-500 to-orange-500",
  "from-rose-500 to-pink-500",
  "from-fuchsia-500 to-purple-500",
  "from-blue-600 to-indigo-500",
  "from-lime-500 to-emerald-500",
];

/** A company's initials on a colour picked from its name: the same company always looks the same. */
function CompanyMark({ name, size }: { name: string; size: "sm" | "md" }) {
  const words = name.replace(/[^\p{L}\p{N} ]/gu, "").split(/\s+/).filter(Boolean);
  const initials = (words.length > 1 ? words[0][0] + words[1][0] : (words[0] ?? "?").slice(0, 2)).toUpperCase();
  let hash = 0;
  for (const ch of name) hash = (hash * 31 + ch.charCodeAt(0)) >>> 0;
  return (
    <span
      aria-hidden
      className={cx(
        "flex shrink-0 items-center justify-center rounded-xl bg-gradient-to-br font-semibold text-white shadow-[inset_0_1px_0_rgb(255_255_255/0.25)]",
        MARK_COLORS[hash % MARK_COLORS.length],
        size === "md" ? "size-11 text-sm" : "size-9 text-xs",
      )}
    >
      {initials}
    </span>
  );
}

function Meta({ icon: Icon, children }: { icon: typeof MapPin; children: React.ReactNode }) {
  return (
    <span className="inline-flex min-w-0 items-center gap-1.5">
      <Icon className="size-3.5 shrink-0 text-label-3" />
      <span className="truncate">{children}</span>
    </span>
  );
}

export function isFresh(job: Job, now = Date.now()) {
  return now - new Date(job.first_seen).getTime() < DAY;
}

export function closingSoon(job: Job, now = Date.now()) {
  if (!job.deadline || job.status !== "open") return false;
  const left = new Date(job.deadline).getTime() - now;
  return left > 0 && left < 7 * DAY;
}

/**
 * One job, as a card in the grid or a row in the list. Pages add their own actions (follow,
 * reach out, details) through `actions`; Apply is always the main button.
 */
export function JobCard({
  job,
  layout,
  isNew,
  actions,
}: {
  job: Job;
  layout: Layout;
  isNew?: boolean;
  actions?: React.ReactNode;
}) {
  const pay = formatPay(job);
  // Some boards leave gaps for missing parts: "Bursa, , Türkiye".
  const location = job.location.split(",").map((p) => p.trim()).filter(Boolean).join(", ");
  const where = job.workplace === "remote" ? "Remote" : [location, WORKPLACE[job.workplace]].filter(Boolean).join(" · ");
  const fresh = isNew ?? isFresh(job);
  const closing = closingSoon(job);
  const flags = job.flags.filter((f) => f !== "unpaid");
  const source = SOURCE_NAMES[job.source] ?? job.source;
  const list = layout === "list";
  const applyHref = safeHref(job.apply_url) ?? safeHref(job.url);

  const meta = (
    <div className={cx("flex min-w-0 text-[13px] text-label-2", list ? "flex-wrap gap-x-4 gap-y-1" : "flex-col gap-1.5")}>
      {where && <Meta icon={MapPin}>{where}</Meta>}
      {pay && (
        <Meta icon={Wallet}>
          <span className={job.stipend_min === 0 ? "text-amber-700 dark:text-amber-300" : "font-medium text-label"}>{pay}</span>
        </Meta>
      )}
      <Meta icon={Briefcase}>
        {JOB_TYPES[job.job_type] ?? job.job_type}
        {job.duration_months ? ` · ${job.duration_months} mo` : ""}
      </Meta>
      {job.deadline && job.status === "open" && (
        <Meta icon={Clock}>Apply by {new Date(job.deadline).toLocaleDateString("en-IN", { day: "numeric", month: "short" })}</Meta>
      )}
    </div>
  );

  const chips = (
    <div className="flex flex-wrap gap-1.5">
      {job.status !== "open" && (
        <Badge tone={job.status === "expired" ? "warning" : "error"}>{job.status === "expired" ? "Expired" : "Closed"}</Badge>
      )}
      <EffortBadge effort={job.effort} />
      {job.signal && <SignalChip signal={job.signal} />}
      {flags.map((f) => (
        <Badge key={f} tone="error">
          <AlertTriangle className="size-3" /> {FLAG_LABELS[f] ?? f}
        </Badge>
      ))}
    </div>
  );

  const skills =
    job.skills.length > 0 ? (
      <div className="flex flex-wrap gap-1">
        {job.skills.slice(0, 3).map((s) => (
          <span key={s} className="rounded-md border border-separator px-1.5 py-0.5 text-[11px] text-label-2">
            {s}
          </span>
        ))}
        {job.skills.length > 3 && (
          <span className="px-1 py-0.5 text-[11px] text-label-3" title={job.skills.slice(3).join(", ")}>
            +{job.skills.length - 3}
          </span>
        )}
      </div>
    ) : null;

  const apply = (
    <a
      href={applyHref}
      target="_blank"
      rel="noreferrer"
      className="pressable inline-flex h-8 items-center gap-1 rounded-full bg-tint px-3.5 text-[13px] font-semibold text-white hover:bg-tint-hover"
    >
      Apply <ArrowUpRight className="size-3.5" />
    </a>
  );

  const via = (
    <span className="min-w-0 truncate text-[11.5px] text-label-3">
      via{" "}
      <a href={safeHref(job.url)} target="_blank" rel="noreferrer" className="hover:text-label hover:underline">
        {source}
      </a>
      {job.also_on.map((a) => (
        <span key={a.url}>
          {", "}
          <a href={safeHref(a.url)} target="_blank" rel="noreferrer" className="hover:text-label hover:underline">
            {SOURCE_NAMES[a.source] ?? a.source}
          </a>
        </span>
      ))}
    </span>
  );

  const badges = (
    <div className="flex shrink-0 gap-1">
      {fresh && (
        <Badge tone="brand">
          <Sparkle className="size-3" /> New
        </Badge>
      )}
      {closing && (
        <Badge tone="warning">
          <Flame className="size-3" /> Closing soon
        </Badge>
      )}
    </div>
  );

  if (list) {
    return (
      <li className="glass glass-interactive flex min-w-0 flex-col gap-3 rounded-2xl border p-4 sm:flex-row sm:items-start sm:gap-4">
        <CompanyMark name={job.company} size="md" />
        <div className="flex min-w-0 flex-1 flex-col gap-2">
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <span className="truncate text-[13px] font-medium text-label-2">{job.company}</span>
            <span className="text-[12px] text-label-3 tabular-nums">· {timeAgo(job.posted_at ?? job.first_seen)}</span>
            {badges}
          </div>
          <h3 className="text-[15.5px] leading-snug font-semibold text-label">{job.role}</h3>
          {meta}
          <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
            {chips}
            {skills}
          </div>
        </div>
        <div className="flex shrink-0 flex-row-reverse items-center justify-end gap-2 sm:flex-col sm:items-end">
          {apply}
          <div className="flex items-center gap-0.5">{actions}</div>
          {via}
        </div>
      </li>
    );
  }

  return (
    <li className="glass glass-interactive flex min-w-0 flex-col gap-3.5 rounded-2xl border p-4">
      <div className="flex items-start gap-3">
        <CompanyMark name={job.company} size="sm" />
        <div className="min-w-0 flex-1">
          <p className="truncate text-[13px] font-medium text-label-2">{job.company}</p>
          <p className="text-[11.5px] text-label-3 tabular-nums">{timeAgo(job.posted_at ?? job.first_seen)}</p>
        </div>
        {badges}
      </div>
      <h3 className="line-clamp-2 text-[15.5px] leading-snug font-semibold text-label" title={job.role}>
        {job.role}
      </h3>
      {meta}
      {chips}
      {skills}
      <div className="mt-auto flex items-center gap-2 border-t border-separator pt-3">
        {apply}
        <div className="flex items-center gap-0.5">{actions}</div>
        <span className="ml-auto flex min-w-0 justify-end">{via}</span>
      </div>
    </li>
  );
}

/** A small icon button for the actions on a card. */
export function CardAction({
  label,
  onClick,
  href,
  active,
  disabled,
  children,
}: {
  label: string;
  onClick?: () => void;
  href?: string;
  active?: boolean;
  disabled?: boolean;
  children: React.ReactNode;
}) {
  const className = cx(
    "pressable flex size-8 items-center justify-center rounded-full transition-colors",
    active ? "text-tint" : "text-label-3 hover:bg-fill-strong hover:text-label",
  );
  if (href) {
    return (
      <Link href={href} aria-label={label} title={label} className={className}>
        {children}
      </Link>
    );
  }
  return (
    <button type="button" onClick={onClick} disabled={disabled} aria-label={label} title={label} className={cx(className, "disabled:cursor-default")}>
      {children}
    </button>
  );
}

export function JobGrid({ layout, children }: { layout: Layout; children: React.ReactNode }) {
  return (
    <ul className={cx("grid grid-cols-1 gap-3", layout === "grid" && "sm:grid-cols-2 lg:grid-cols-3")}>{children}</ul>
  );
}

export function JobGridSkeleton({ layout }: { layout: Layout }) {
  return (
    <JobGrid layout={layout}>
      {Array.from({ length: 6 }, (_, i) => (
        <li key={i} className="glass flex flex-col gap-3 rounded-2xl border p-4">
          <div className="flex items-center gap-3">
            <Skeleton className="size-9 rounded-xl" />
            <div className="flex flex-1 flex-col gap-1.5">
              <Skeleton className="h-3.5 w-1/3" />
              <Skeleton className="h-3 w-1/5" />
            </div>
          </div>
          <Skeleton className="h-5 w-4/5" />
          <Skeleton className="h-3.5 w-1/2" />
          <Skeleton className="h-3.5 w-2/5" />
          <div className="mt-2 flex gap-2 border-t border-separator pt-3">
            <Skeleton className="h-8 w-20 rounded-full" />
          </div>
        </li>
      ))}
    </JobGrid>
  );
}

/** Previous / page n of m / Next. */
export function Pager({ page, pages, onPage }: { page: number; pages: number; onPage: (p: number) => void }) {
  if (pages <= 1) return null;
  const btn = "pressable h-9 rounded-full border field px-4 text-[13px] font-medium text-label disabled:cursor-not-allowed disabled:opacity-40";
  return (
    <nav aria-label="Pages" className="flex items-center justify-center gap-3 pt-2">
      <button className={btn} disabled={page <= 1} onClick={() => onPage(page - 1)}>
        Previous
      </button>
      <span className="text-xs text-label-3 tabular-nums">
        Page {page} of {pages}
      </span>
      <button className={btn} disabled={page >= pages} onClick={() => onPage(page + 1)}>
        Next
      </button>
    </nav>
  );
}
