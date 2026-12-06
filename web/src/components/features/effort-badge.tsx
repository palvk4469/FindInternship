import { Badge } from "@/components/ui";
import type { Effort } from "@/lib/types";

// What the apply link suggests, never a promise: a page can change after we last looked.
// Short labels for the chip, which repeats on every card; the full sentence shows on hover.
const EFFORT: Record<Effort, { label: string; detail: string; tone: "neutral" | "success" | "warning" }> = {
  email: { label: "Apply by email", detail: "Apply by email", tone: "success" },
  no_account: { label: "No account needed", detail: "No account needed to apply", tone: "success" },
  internshala_account: {
    label: "Internshala login",
    detail: "Uses your Internshala account",
    tone: "neutral",
  },
  portal_account: {
    label: "Naukri/LinkedIn login",
    detail: "Needs a Naukri or LinkedIn account",
    tone: "neutral",
  },
  company_account: {
    label: "May need an account",
    detail: "May need an account on the company site",
    tone: "warning",
  },
  unknown: { label: "Check how to apply", detail: "Check how to apply", tone: "neutral" },
};

export function EffortBadge({ effort }: { effort: Effort }) {
  const { label, detail, tone } = EFFORT[effort] ?? EFFORT.unknown;
  return (
    <span title={detail} aria-label={detail}>
      <Badge tone={tone}>{label}</Badge>
    </span>
  );
}
