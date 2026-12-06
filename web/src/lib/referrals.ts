import type { Evidence } from "@/lib/outreach";

export type ReferralStatus = "new" | "asked" | "referred" | "applied" | "declined" | "closed";

export type ParsedPost = {
  company: string;
  role: string;
  poster_name: string;
  poster_headline: string;
  post_url: string;
  apply_url: string;
  contact_email: string;
  deadline: string;
  links: string[];
};

export type ReferralLead = {
  id: string;
  company: string;
  role: string;
  job_id: string | null;
  job_url: string;
  job_role: string;
  post_url: string;
  post_text: string;
  poster_name: string;
  poster_headline: string;
  contact_email: string;
  apply_url: string;
  deadline: string;
  note: string;
  message: string;
  method: string;
  evidence: Evidence[];
  status: ReferralStatus;
  follow_up_at: string | null;
  notes: string;
  people_search: { label: string; url: string }[];
  created_at: string;
  updated_at: string;
};

export const REFERRAL_STATUS: Record<ReferralStatus, { label: string; tone: "neutral" | "success" | "warning" | "error" | "brand" }> = {
  new: { label: "To ask", tone: "brand" },
  asked: { label: "Asked", tone: "warning" },
  referred: { label: "Referred", tone: "success" },
  applied: { label: "Applied", tone: "success" },
  declined: { label: "Declined", tone: "error" },
  closed: { label: "Closed", tone: "neutral" },
};
