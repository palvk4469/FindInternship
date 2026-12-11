/** Listings come from other websites: only follow links that can't run code here. */
export function safeHref(url: string | null | undefined): string | undefined {
  return url && /^(https?:|mailto:)/i.test(url.trim()) ? url : undefined;
}

export const SOURCE_NAMES: Record<string, string> = {
  greenhouse: "Greenhouse",
  lever: "Lever",
  ashby: "Ashby",
  smartrecruiters: "SmartRecruiters",
  recruitee: "Recruitee",
  workable: "Workable",
  breezy: "Breezy HR",
  careerlift: "Careerlift",
  internshala: "Internshala",
};

/** Where the student finishes an application FindIntern can't submit: the job site it came
 *  from, or the company's own careers page. */
export function applySite(job: { source: string; apply_kind: string }): string {
  return job.apply_kind === "portal" ? (SOURCE_NAMES[job.source] ?? job.source) : "company site";
}

export const FLAG_LABELS: Record<string, string> = {
  unpaid: "Unpaid",
  fee_required: "Asks for a fee",
  commission_only: "Commission only",
  mlm: "Looks like network marketing",
  messaging_only: "Apply via chat app only",
  free_email_recruiter: "Recruiter uses a personal email",
  implausible_pay: "Pay looks too good to be true",
};

const inr = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 });

/** Yearly pay in lakh, as salaries are quoted in India: 50000 a month is "6". */
const lpa = (monthly: number) => {
  const value = (monthly * 12) / 100_000;
  return value >= 10 ? Math.round(value).toString() : value.toFixed(1).replace(/\.0$/, "");
};

/** Stipends per month; salaries for full-time jobs as LPA ("₹6–8 LPA"). */
export function formatPay(job: {
  stipend_min: number | null;
  stipend_max: number | null;
  stipend_text: string;
  job_type?: string;
}) {
  if (job.stipend_min === 0) return "Unpaid";
  if (job.stipend_min != null && job.stipend_max != null) {
    if (job.job_type === "full_time") {
      return job.stipend_min === job.stipend_max
        ? `₹${lpa(job.stipend_min)} LPA`
        : `₹${lpa(job.stipend_min)}–${lpa(job.stipend_max)} LPA`;
    }
    return job.stipend_min === job.stipend_max
      ? `${inr.format(job.stipend_min)}/month`
      : `${inr.format(job.stipend_min)} – ${inr.format(job.stipend_max)}/month`;
  }
  return job.stipend_text || "";
}

/** What kind of job it is, as a student reads it: a full-time job a new graduate can get is a
 *  fresher job. */
export function jobKind(job: { job_type: string; level?: string }): string {
  if (job.job_type === "internship") return "Internship";
  if (job.job_type === "full_time") {
    return { entry: "Fresher job", mid: "Mid-level", senior: "Senior", lead: "Lead" }[job.level ?? ""] ?? "Full-time";
  }
  return { part_time: "Part-time", contract: "Contract" }[job.job_type] ?? job.job_type;
}

/** The "Looking for" choices every job list shares (backend: services/search.py). */
export const LOOKING_FOR = [
  { value: "early", label: "Internships + fresher jobs" },
  { value: "internship", label: "Internships" },
  { value: "fresher", label: "Fresher jobs" },
  { value: "experienced", label: "Experienced roles" },
  { value: "full_time", label: "All full-time jobs" },
  { value: "", label: "Any type" },
] as const;

export type LookingFor = (typeof LOOKING_FOR)[number]["value"] | "part_time" | "contract";

/** Where someone is: experienced from 2 years of work (backend services/career.py). */
export const EXPERIENCED_FROM = 2;

/** The default: roles at their level for people with experience; otherwise internships, plus
 *  fresher jobs if their preferences include full-time. */
export function lookingForFrom(jobTypes: string[] | undefined, years?: number | null): LookingFor {
  if ((years ?? 0) >= EXPERIENCED_FROM) return "experienced";
  return jobTypes?.includes("full_time") ? (jobTypes.includes("internship") ? "early" : "fresher") : "internship";
}

export function timeAgo(iso: string | null): string {
  if (!iso) return "";
  const days = Math.floor((Date.now() - new Date(iso).getTime()) / 86_400_000);
  if (days <= 0) return "today";
  if (days === 1) return "yesterday";
  if (days < 30) return `${days} days ago`;
  const months = Math.floor(days / 30);
  return `${months} month${months > 1 ? "s" : ""} ago`;
}

export const POSTED_WITHIN_OPTIONS = [
  { value: "1", label: "Last 24 hours" },
  { value: "7", label: "Last 7 days" },
  { value: "14", label: "Last 14 days" },
  { value: "30", label: "Last 30 days" },
  { value: "90", label: "Last 90 days" },
  { value: "", label: "Any time" },
] as const;

export const JOB_SORT_OPTIONS = [
  { value: "newest", label: "Latest posted" },
  { value: "oldest", label: "Oldest first" },
  { value: "stipend", label: "Highest pay" },
  { value: "effort", label: "Easiest to apply" },
  { value: "deadline", label: "Closing soon" },
] as const;

/** The sort choices: "Best match" (title has the words first) only makes sense while searching. */
export function jobSortOptions(searching: boolean) {
  return searching ? [{ value: "relevance", label: "Best match" }, ...JOB_SORT_OPTIONS] : JOB_SORT_OPTIONS;
}

/** What the Sort select shows: "relevance" with nothing typed is just the newest first. */
export function shownSort(sort: string, q: string): string {
  return sort === "relevance" && !q.trim() ? "newest" : sort;
}

// Keys the backend knows (services/places.py), each matching a city's other names too.
export const CITY_OPTIONS = [
  { value: "", label: "Any city" },
  { value: "bengaluru", label: "Bengaluru" },
  { value: "delhi-ncr", label: "Delhi NCR" },
  { value: "mumbai", label: "Mumbai" },
  { value: "pune", label: "Pune" },
  { value: "hyderabad", label: "Hyderabad" },
  { value: "chennai", label: "Chennai" },
  { value: "kolkata", label: "Kolkata" },
  { value: "ahmedabad", label: "Ahmedabad" },
  { value: "kochi", label: "Kochi" },
] as const;

// Jobs that don't say how much experience they want are always kept.
export const MAX_YEARS_OPTIONS = [
  { value: "", label: "Any experience" },
  { value: "1", label: "Asks 0–1 yr" },
  { value: "2", label: "Asks up to 2 yrs" },
  { value: "5", label: "Asks up to 5 yrs" },
  { value: "8", label: "Asks up to 8 yrs" },
] as const;

export const JOB_STATUS_OPTIONS = [
  { value: "open", label: "Open only" },
  { value: "closed", label: "Closed" },
  { value: "expired", label: "Expired" },
  { value: "all", label: "All statuses" },
] as const;

export const MIN_STIPEND_OPTIONS = [
  { value: "", label: "Any pay" },
  { value: "5000", label: "₹5,000+ / mo" },
  { value: "10000", label: "₹10,000+ / mo" },
  { value: "20000", label: "₹20,000+ / mo" },
  { value: "40000", label: "₹40,000+ / mo" },
] as const;

// Salaries, stored per month like stipends: 3 LPA is ₹25,000 a month.
const SALARY_OPTIONS = [
  { value: "25000", label: "₹3 LPA+" },
  { value: "50000", label: "₹6 LPA+" },
  { value: "83333", label: "₹10 LPA+" },
  { value: "125000", label: "₹15 LPA+" },
] as const;
const SENIOR_SALARY_OPTIONS = [
  { value: "166667", label: "₹20 LPA+" },
  { value: "250000", label: "₹30 LPA+" },
  { value: "416667", label: "₹50 LPA+" },
] as const;

/** Minimum-pay steps that fit what the student is looking for. */
export function payOptions(kind: string): { value: string; label: string }[] {
  if (kind === "internship") return [...MIN_STIPEND_OPTIONS];
  if (kind === "fresher") return [{ value: "", label: "Any pay" }, ...SALARY_OPTIONS];
  if (kind === "experienced" || kind === "full_time") {
    return [{ value: "", label: "Any pay" }, ...SALARY_OPTIONS.slice(1), ...SENIOR_SALARY_OPTIONS];
  }
  return [...MIN_STIPEND_OPTIONS, ...SALARY_OPTIONS.slice(1)];
}

// Words in the search box that name a filter (mirrors backend services/search.py), so the
// filters change to match what the student typed: "remote fresher react".
const KIND_WORDS: [RegExp, LookingFor][] = [
  [/\b(new[\s-]?grads?|entry[\s-]?level|full[\s-]?time|freshers?|fresher jobs?)\b/gi, "fresher"],
  [/\b(internships?|interns?)\b/gi, "internship"],
  [/\b(experienced|lateral)\b/gi, "experienced"],
];
const REMOTE_WORDS = /\b(remote|wfh|work[\s-]from[\s-]home)\b/gi;

export function readSearch(q: string): { q: string; kind?: LookingFor; remote: boolean } {
  let text = q;
  const named = new Set<LookingFor>();
  for (const [pattern, wordKind] of KIND_WORDS) {
    if (text.match(pattern)) {
      text = text.replace(pattern, " ");
      named.add(wordKind);
    }
  }
  // Mirrors read_query: "intern or fresher" asks for both.
  let kind: LookingFor | undefined = [...named][0];
  if (named.size > 1) {
    kind = named.has("internship") ? (named.size === 2 && named.has("fresher") ? "early" : "") : "full_time";
  }
  const remote = !!text.match(REMOTE_WORDS);
  if (remote) text = text.replace(REMOTE_WORDS, " ");
  return { q: text.replace(/\s+/g, " ").trim(), kind, remote };
}
