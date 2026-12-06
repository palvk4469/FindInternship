import { ApiError, api } from "@/lib/api";
import type { Signal } from "@/lib/types";

export type Evidence = { kind: "fact" | "signal" | "job"; label: string; url?: string; id?: string };

export type Outreach = {
  id: string;
  company: string;
  company_norm: string;
  job_id: string | null;
  job_role: string;
  signal: Signal | null;
  to_address: string;
  to_name: string;
  subject: string;
  body: string;
  evidence: Evidence[];
  quality: number;
  quality_notes: string[];
  method: string;
  has_attachment: boolean;
  status: "draft" | "queued" | "sending" | "sent" | "replied" | "failed" | "closed";
  error: string;
  scheduled_at: string | null;
  sent_at: string | null;
  replied_at: string | null;
  reply_kind: "" | "positive" | "neutral" | "negative" | "auto" | "bounce";
  followups_sent: number;
  next_followup_at: string | null;
  followup_status: "" | "ready" | "queued" | "sending";
  followup_body: string;
  auto_followup: boolean;
  created_at: string;
};

export type OutreachStart = {
  company?: string;
  job_id?: string;
  signal_id?: string;
  contact_id?: string;
  to_address?: string;
  to_name?: string;
};

export const REPLY_KIND: Record<Exclude<Outreach["reply_kind"], "">, { label: string; tone: "success" | "warning" | "error" | "neutral" | "brand" }> = {
  positive: { label: "Interested", tone: "success" },
  neutral: { label: "Replied", tone: "brand" },
  negative: { label: "Not now", tone: "neutral" },
  auto: { label: "Auto-reply", tone: "neutral" },
  bounce: { label: "Bounced", tone: "error" },
};

/** Create a draft, or find the one already in progress for that company. Returns its id. */
export async function startOutreach(body: OutreachStart): Promise<string> {
  try {
    return (await api<Outreach>("/outreach", { json: body })).id;
  } catch (err) {
    if (err instanceof ApiError && err.status === 409 && typeof err.data.id === "string") return err.data.id;
    throw err;
  }
}
