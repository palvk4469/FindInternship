import { CITY_OPTIONS, LOOKING_FOR } from "@/lib/format";

/** What a plain-words question was read as (backend `services/ask.py`). */
export type Understood = {
  q: string;
  job_type: string;
  workplace: string;
  location: string;
  min_stipend: number | null;
  max_years: number | null;
  max_age_days: number | null;
  paid_only: boolean;
  summary: string;
  fixed: string[];
  relaxed: string[];
  note: string;
  total: number;
  used_ai: boolean;
};

/** The filters every job list shares, as the page keeps them (strings, "" = not set). */
export type AskFilters = {
  q: string;
  job_type: string;
  workplace: string;
  location: string;
  min_stipend: string;
  max_years: string;
  max_age_days: string;
  paid_only: boolean;
};

export function filtersFrom(u: Understood): AskFilters {
  return {
    q: u.q,
    job_type: u.job_type,
    workplace: u.workplace,
    location: u.location,
    min_stipend: u.min_stipend ? String(u.min_stipend) : "",
    max_years: u.max_years === null ? "" : String(u.max_years),
    max_age_days: u.max_age_days ? String(u.max_age_days) : "",
    paid_only: u.paid_only,
  };
}

/** The page's filters sent along with a question, so it only changes what it names. */
export function askParams(text: string, f: AskFilters): Record<string, string> {
  const params: Record<string, string> = { text };
  for (const key of ["job_type", "workplace", "location", "min_stipend", "max_years", "max_age_days"] as const) {
    if (f[key]) params[key] = f[key];
  }
  if (f.paid_only) params.paid_only = "true";
  return params;
}

export function cityLabel(key: string): string {
  return CITY_OPTIONS.find((o) => o.value === key)?.label ?? key.replace(/\b\w/g, (c) => c.toUpperCase());
}

export function rupees(n: number): string {
  return `₹${n.toLocaleString("en-IN")}`;
}

/** Each filter in force, in plain words, so a student sees why these jobs and can drop one. */
export function filterChips(f: AskFilters): { key: keyof AskFilters; label: string }[] {
  const chips: { key: keyof AskFilters; label: string }[] = [];
  if (f.q) chips.push({ key: "q", label: `“${f.q}”` });
  if (f.job_type) {
    const kind = LOOKING_FOR.find((o) => o.value === f.job_type)?.label;
    chips.push({ key: "job_type", label: kind ?? f.job_type.replace("_", "-") + " jobs" });
  }
  if (f.workplace) chips.push({ key: "workplace", label: { remote: "Remote", hybrid: "Hybrid", onsite: "On-site" }[f.workplace] ?? f.workplace });
  if (f.location) chips.push({ key: "location", label: `In ${cityLabel(f.location)}` });
  if (f.min_stipend) {
    const n = Number(f.min_stipend);
    chips.push({
      key: "min_stipend",
      label: n >= 40000 && f.job_type !== "internship" ? `₹${(Math.round((n * 12) / 10000) / 10).toString()} lakh a year+` : `${rupees(n)}+ a month`,
    });
  } else if (f.paid_only) chips.push({ key: "paid_only", label: "Paid only" });
  if (f.max_years) chips.push({ key: "max_years", label: `Asks up to ${f.max_years} yr${f.max_years === "1" ? "" : "s"}` });
  if (f.max_age_days) chips.push({ key: "max_age_days", label: f.max_age_days === "1" ? "Posted today" : `Last ${f.max_age_days} days` });
  return chips;
}

/** What ✕ on a chip sets. */
export function cleared(key: keyof AskFilters): Partial<AskFilters> {
  if (key === "paid_only") return { paid_only: false };
  if (key === "min_stipend") return { min_stipend: "", paid_only: false };
  return { [key]: "" };
}

/** Questions anyone can tap, for visitors without a profile. */
export const PUBLIC_EXAMPLES = [
  "Internships in Bengaluru",
  "Remote internships above ₹10k",
  "Fresher jobs posted this week",
  "Data analyst jobs in Pune",
  "Paid internships posted today",
];

/** A select's options plus the value a question set, if the list doesn't have it ("Jaipur"). */
export function withCurrent<T extends { value: string; label: string }>(
  options: readonly T[],
  value: string,
  label: (value: string) => string,
): { value: string; label: string }[] {
  return !value || options.some((o) => o.value === value) ? [...options] : [...options, { value, label: label(value) }];
}
