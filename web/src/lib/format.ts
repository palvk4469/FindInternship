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
  careerlift: "Careerlift",
  internshala: "Internshala",
};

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
