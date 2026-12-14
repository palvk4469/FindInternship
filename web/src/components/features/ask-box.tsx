"use client";

import { Search, Sparkles, X } from "lucide-react";

import { Button } from "@/components/ui";
import { type AskFilters, cleared, filterChips } from "@/lib/ask";

/**
 * One box for any question in plain words ("react internships in Pune above 15k"), with ready
 * questions to tap underneath. Made for a phone and for someone who won't learn a search syntax.
 */
export function AskBox({
  value,
  onChange,
  onAsk,
  examples,
  busy = false,
  label = "Ask for jobs in your own words",
}: {
  value: string;
  onChange: (text: string) => void;
  onAsk: (text: string) => void;
  examples: string[];
  busy?: boolean;
  label?: string;
}) {
  return (
    <form
      className="flex flex-col gap-2.5"
      onSubmit={(e) => {
        e.preventDefault();
        onAsk(value.trim());
      }}
    >
      <div className="relative flex items-center">
        <Search className="pointer-events-none absolute left-3.5 size-4 text-label-3" />
        <input
          aria-label={label}
          enterKeyHint="search"
          className="field h-12 w-full rounded-full border pr-[5.5rem] pl-10 text-[15px] outline-none"
          placeholder="Try: react internships in Pune above 15k"
          maxLength={300}
          value={value}
          onChange={(e) => onChange(e.target.value)}
        />
        {value && (
          <button
            type="button"
            aria-label="Clear"
            onClick={() => onChange("")}
            className="absolute right-[4.6rem] flex size-8 items-center justify-center rounded-full text-label-3 hover:bg-fill"
          >
            <X className="size-4" />
          </button>
        )}
        <div className="absolute right-1.5">
          <Button type="submit" size="sm" loading={busy}>
            Find
          </Button>
        </div>
      </div>
      {examples.length > 0 && (
        <div className="-mx-3 flex gap-2 overflow-x-auto px-3 pb-0.5 [scrollbar-width:none] sm:mx-0 sm:flex-wrap sm:px-0">
          {examples.map((e) => (
            <button
              key={e}
              type="button"
              onClick={() => {
                onChange(e);
                onAsk(e);
              }}
              className="pressable inline-flex min-h-9 shrink-0 items-center gap-1.5 rounded-full border border-separator bg-fill/40 px-3.5 text-[13px] font-medium text-label hover:bg-fill"
            >
              <Sparkles className="size-3.5 text-tint" />
              {e}
            </button>
          ))}
        </div>
      )}
    </form>
  );
}

/** "Showing: “react” · Internships · In Pune · ₹15,000+ a month", each with a ✕. */
export function ShowingLine({
  filters,
  onChange,
  note,
  fixed = [],
}: {
  filters: AskFilters;
  onChange: (patch: Partial<AskFilters>) => void;
  note?: string;
  fixed?: string[];
}) {
  const chips = filterChips(filters);
  if (!chips.length && !note) return null;
  return (
    <div className="flex flex-col gap-1.5">
      {chips.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5 text-[13px]">
          <span className="font-medium text-label-2">Showing:</span>
          {chips.map((c) => (
            <span key={c.key} className="inline-flex items-center gap-0.5 rounded-full bg-tint/10 py-0.5 pr-0.5 pl-2.5 font-medium text-tint">
              {c.label}
              <button
                type="button"
                aria-label={`Remove ${c.label}`}
                onClick={() => onChange(cleared(c.key))}
                className="flex size-7 items-center justify-center rounded-full hover:bg-tint/15"
              >
                <X className="size-3.5" />
              </button>
            </span>
          ))}
        </div>
      )}
      {fixed.length > 0 && <p className="text-xs text-label-3">Spelling: {fixed.join(", ")}</p>}
      {note && <p className="text-[13px] text-amber-700 dark:text-amber-400">{note}</p>}
    </div>
  );
}
