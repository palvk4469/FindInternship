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

export function formatPay(job: { stipend_min: number | null; stipend_max: number | null; stipend_text: string }) {
  if (job.stipend_min === 0) return "Unpaid";
  if (job.stipend_min != null && job.stipend_max != null) {
    return job.stipend_min === job.stipend_max
      ? `${inr.format(job.stipend_min)}/month`
      : `${inr.format(job.stipend_min)} – ${inr.format(job.stipend_max)}/month`;
  }
  return job.stipend_text || "";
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
