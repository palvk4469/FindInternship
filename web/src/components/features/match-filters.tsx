"use client";

import { useState } from "react";
import { Search, SlidersHorizontal, X } from "lucide-react";

import { Select } from "@/components/ui";
import { MAX_YEARS_OPTIONS, POSTED_WITHIN_OPTIONS, SOURCE_NAMES, payOptions } from "@/lib/format";

export type MatchFilters = {
  q: string;
  /** "" = everything their preferences ask for; otherwise one kind of job. */
  kind: "" | "internship" | "fresher" | "experienced" | "full_time";
  minScore: string;
  minStipend: string;
  workplace: string[];
  source: string;
  location: string;
  maxYears: string;
  maxAgeDays: string;
  sort: "best" | "newest" | "oldest" | "stipend" | "effort" | "deadline";
};

export const NO_FILTERS: MatchFilters = {
  q: "",
  kind: "",
  minScore: "",
  minStipend: "",
  workplace: [],
  source: "",
  location: "",
  maxYears: "",
  maxAgeDays: "",
  sort: "best",
};

const WORKPLACES = [
  { value: "remote", label: "Remote" },
  { value: "hybrid", label: "Hybrid" },
  { value: "onsite", label: "On-site" },
];

/** How many filters narrow the list (sorting doesn't count). */
export function activeCount(f: MatchFilters): number {
  return [
    f.q.trim(),
    f.kind,
    f.minScore,
    f.minStipend,
    f.workplace.length ? "x" : "",
    f.source,
    f.location.trim(),
    f.maxYears,
    f.maxAgeDays,
  ].filter(Boolean).length;
}

/** The filters as `/api/matches` query parameters. */
export function filterQuery(f: MatchFilters): Record<string, string | string[]> {
  const q: Record<string, string | string[]> = {};
  if (f.q.trim()) q.q = f.q.trim();
  if (f.kind) q.job_type = f.kind;
  if (f.minScore) q.min_score = f.minScore;
  if (f.minStipend) q.min_stipend = f.minStipend;
  if (f.workplace.length) q.workplace = f.workplace;
  if (f.source) q.source = f.source;
  if (f.location.trim()) q.location = f.location.trim();
  if (f.maxYears) q.max_years = f.maxYears;
  if (f.maxAgeDays) q.max_age_days = f.maxAgeDays;
  if (f.sort !== "best") q.sort = f.sort;
  return q;
}

/** Which "Looking for" choices fit someone: "" when they want one kind of job only. */
export type KindChoice = "" | "both" | "experienced";

const KIND_OPTIONS: Record<Exclude<KindChoice, "">, { value: MatchFilters["kind"]; label: string }[]> = {
  both: [
    { value: "", label: "Internships + jobs" },
    { value: "internship", label: "Internships" },
    { value: "fresher", label: "Fresher jobs" },
    { value: "full_time", label: "All full-time jobs" },
  ],
  experienced: [
    { value: "", label: "All my matches" },
    { value: "experienced", label: "Experienced roles" },
    { value: "fresher", label: "Fresher jobs" },
  ],
};

export function MatchFilterBar({
  value,
  onChange,
  kinds = "",
}: {
  value: MatchFilters;
  onChange: (f: MatchFilters) => void;
  /** Whether they may narrow to one kind of job, and which kinds fit their stage. */
  kinds?: KindChoice;
}) {
  const [open, setOpen] = useState(false);
  // Text fields apply on Enter or when you leave them, not on every keystroke.
  const [q, setQ] = useState(value.q);
  const [location, setLocation] = useState(value.location);
  const set = (patch: Partial<MatchFilters>) => onChange({ ...value, ...patch });
  const count = activeCount(value);
  // Only full-time jobs say how much experience they want.
  const showYears = kinds !== "" && value.kind !== "internship";

  function toggleWorkplace(w: string) {
    set({ workplace: value.workplace.includes(w) ? value.workplace.filter((x) => x !== w) : [...value.workplace, w] });
  }

  return (
    <div className="flex flex-col gap-3 rounded-3xl border glass p-3 sm:p-4">
      <div className="flex items-center gap-2">
        <form
          className="relative flex-1"
          onSubmit={(e) => {
            e.preventDefault();
            set({ q });
          }}
        >
          <Search className="pointer-events-none absolute top-1/2 left-3.5 size-4 -translate-y-1/2 text-label-3" />
          <input
            aria-label="Search matches"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            onBlur={() => q !== value.q && set({ q })}
            placeholder="Search role, skill, company or city"
            className="field h-10 w-full rounded-full border pr-4 pl-10 text-sm outline-none"
          />
        </form>
        <button
          type="button"
          onClick={() => setOpen((o) => !o)}
          aria-expanded={open}
          className="pressable inline-flex h-10 items-center gap-1.5 rounded-full border border-separator px-4 text-sm font-medium text-label sm:hidden"
        >
          <SlidersHorizontal className="size-4" />
          Filters
          {count > 0 && (
            <span className="flex size-5 items-center justify-center rounded-full bg-tint text-[11px] font-semibold text-white">
              {count}
            </span>
          )}
        </button>
      </div>

      <div className={`${open ? "flex" : "hidden"} flex-col gap-3 sm:flex`}>
        <div className="flex flex-wrap items-center gap-2">
          <span className="mr-1 text-[13px] font-medium text-label-2">Work mode</span>
          {WORKPLACES.map((w) => {
            const on = value.workplace.includes(w.value);
            return (
              <button
                key={w.value}
                type="button"
                aria-pressed={on}
                onClick={() => toggleWorkplace(w.value)}
                className={`pressable rounded-full border px-3.5 py-1.5 text-[13px] font-medium transition-colors duration-200 ${
                  on ? "border-tint bg-tint text-white" : "border-separator text-label hover:bg-fill"
                }`}
              >
                {w.label}
              </button>
            );
          })}
          {count > 0 && (
            <button
              type="button"
              onClick={() => {
                setQ("");
                setLocation("");
                onChange({ ...NO_FILTERS, sort: value.sort });
              }}
              className="pressable ml-auto inline-flex items-center gap-1 rounded-full px-3 py-1.5 text-[13px] font-medium text-tint hover:bg-fill"
            >
              <X className="size-3.5" /> Clear {count === 1 ? "filter" : `${count} filters`}
            </button>
          )}
        </div>

        <div className={`grid grid-cols-2 gap-3 ${showYears ? "lg:grid-cols-8" : kinds ? "lg:grid-cols-7" : "lg:grid-cols-6"}`}>
          {kinds && (
            <Select
              label="Looking for"
              value={value.kind}
              onChange={(e) =>
                set({
                  kind: e.target.value as MatchFilters["kind"],
                  minStipend: "",
                  ...(e.target.value === "internship" ? { maxYears: "" } : {}),
                })
              }
            >
              {KIND_OPTIONS[kinds].map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </Select>
          )}
          {showYears && (
            <Select label="Experience asked" value={value.maxYears} onChange={(e) => set({ maxYears: e.target.value })}>
              {MAX_YEARS_OPTIONS.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </Select>
          )}
          <Select label="Score" value={value.minScore} onChange={(e) => set({ minScore: e.target.value })}>
            <option value="">Above my bar</option>
            <option value="0">Any score</option>
            <option value="50">50 and up</option>
            <option value="65">65 and up</option>
            <option value="80">80 and up</option>
            <option value="90">90 and up</option>
          </Select>
          <Select label="Pay" value={value.minStipend} onChange={(e) => set({ minStipend: e.target.value })}>
            {payOptions(value.kind || { both: "", experienced: "experienced", "": "internship" }[kinds]).map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </Select>
          <Select label="Platform" value={value.source} onChange={(e) => set({ source: e.target.value })}>
            <option value="">All platforms</option>
            {Object.entries(SOURCE_NAMES).map(([k, name]) => (
              <option key={k} value={k}>
                {name}
              </option>
            ))}
          </Select>
          <Select label="Posted within" value={value.maxAgeDays} onChange={(e) => set({ maxAgeDays: e.target.value })}>
            {POSTED_WITHIN_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </Select>
          <form
            className="flex flex-col gap-1.5"
            onSubmit={(e) => {
              e.preventDefault();
              set({ location });
            }}
          >
            <label htmlFor="match-location" className="pl-1 text-[13px] font-medium text-label-2">
              Location
            </label>
            <input
              id="match-location"
              value={location}
              onChange={(e) => setLocation(e.target.value)}
              onBlur={() => location !== value.location && set({ location })}
              placeholder="City or country"
              className="field w-full rounded-xl border px-4 py-2.5 text-[15px] outline-none"
            />
          </form>
          <Select
            label="Sort by"
            value={value.sort}
            onChange={(e) => set({ sort: e.target.value as MatchFilters["sort"] })}
          >
            <option value="best">Best match</option>
            <option value="newest">Latest posted</option>
            <option value="oldest">Oldest first</option>
            <option value="stipend">Highest pay</option>
            <option value="effort">Easiest to apply</option>
            <option value="deadline">Closing soon</option>
          </Select>
        </div>
        {value.minStipend && (
          <p className="pl-1 text-xs text-label-3">
            Listings that don&apos;t state their pay in rupees are hidden while a minimum is set.
          </p>
        )}
      </div>
    </div>
  );
}
