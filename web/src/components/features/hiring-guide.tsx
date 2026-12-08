import { ExternalLink } from "lucide-react";

import { safeHref } from "@/lib/format";
import type { HiringGuide } from "@/lib/types";

const checked = (iso: string) => new Date(iso).toLocaleDateString([], { month: "short", year: "numeric" });

function OutLink({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <a
      href={safeHref(href)}
      target="_blank"
      rel="noreferrer"
      className="inline-flex items-center gap-1 font-medium text-tint hover:underline"
    >
      {children} <ExternalLink className="size-3" />
    </a>
  );
}

/** How a company says it hires: its rounds, what it looks for and how to prepare, each from the
 *  company's own pages. Only careers links when the company doesn't publish its process. */
export function HiringGuideView({ guide }: { guide: HiringGuide }) {
  const process = guide.stages.length > 0 || guide.asks.length > 0;
  return (
    <div className="flex flex-col gap-4 text-sm leading-relaxed text-label-2">
      {guide.stages.length > 0 && (
        <div>
          <h4 className="mb-1.5 text-xs font-semibold tracking-wide text-label-3 uppercase">The rounds</h4>
          <ol className="flex flex-col gap-1.5">
            {guide.stages.map((stage, i) => (
              <li key={stage} className="flex gap-2.5">
                <span className="flex size-5 shrink-0 items-center justify-center rounded-full bg-tint/12 text-[11px] font-semibold text-tint tabular-nums">
                  {i + 1}
                </span>
                <span className="text-label">{stage}</span>
              </li>
            ))}
          </ol>
        </div>
      )}
      {guide.asks.length > 0 && (
        <div>
          <h4 className="mb-1.5 text-xs font-semibold tracking-wide text-label-3 uppercase">What they look for</h4>
          <ul className="list-disc space-y-1 pl-5">
            {guide.asks.map((a) => (
              <li key={a}>{a}</li>
            ))}
          </ul>
        </div>
      )}
      {guide.prepare.length > 0 && (
        <div>
          <h4 className="mb-1.5 text-xs font-semibold tracking-wide text-label-3 uppercase">How to prepare</h4>
          <ul className="flex flex-col gap-1.5">
            {guide.prepare.map((p) => (
              <li key={p.url + p.text}>
                <OutLink href={p.url}>{p.text}</OutLink>
              </li>
            ))}
          </ul>
        </div>
      )}
      {guide.notes.map((n) => (
        <p key={n} className="rounded-lg bg-fill p-2.5 text-xs">
          {n}
        </p>
      ))}
      {!process && <p>{guide.name} doesn&apos;t publish its interview process. Its careers pages are the best place to start.</p>}
      <div className="flex flex-wrap gap-x-4 gap-y-1.5 text-xs">
        <OutLink href={guide.careers_url}>{guide.name} careers</OutLink>
        {guide.students_url && <OutLink href={guide.students_url}>Students and graduates</OutLink>}
      </div>
      <p className="text-[11px] text-label-3">
        From {guide.name}&apos;s own pages (
        {guide.sources.map((s, i) => (
          <span key={s}>
            {i > 0 && ", "}
            <a href={safeHref(s)} target="_blank" rel="noreferrer" className="underline">
              source{guide.sources.length > 1 ? ` ${i + 1}` : ""}
            </a>
          </span>
        ))}
        ), checked {checked(guide.last_verified)}. Processes change, so check their page before an interview.
      </p>
    </div>
  );
}
