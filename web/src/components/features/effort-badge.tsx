import { Badge } from "@/components/ui";
import type { Effort } from "@/lib/types";

// What the apply link suggests, never a promise: a page can change after we last looked.
const EFFORT: Record<Effort, { label: string; tone: "neutral" | "success" | "warning" }> = {
  email: { label: "Apply by email", tone: "success" },
  no_account: { label: "No account needed", tone: "success" },
  internshala_account: { label: "Uses your Internshala account", tone: "neutral" },
  portal_account: { label: "Needs a Naukri or LinkedIn account", tone: "neutral" },
  company_account: { label: "May need an account on the company site", tone: "warning" },
  unknown: { label: "Check how to apply", tone: "neutral" },
};

export function EffortBadge({ effort }: { effort: Effort }) {
  const { label, tone } = EFFORT[effort] ?? EFFORT.unknown;
  return <Badge tone={tone}>{label}</Badge>;
}
