"use client";

import { useId } from "react";
import { ChevronDown } from "lucide-react";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const PRESENT = /^(present|current(ly)?|now|ongoing|till date|to date)$/i;

export type MonthYear = { month: number | null; year: number | null; present: boolean };

/** Reads what resumes and people write: "December 2025", "Dec '25", "12/2025", "2026", "Present". */
export function parseMonthYear(text: string): MonthYear | null {
  const t = text.trim();
  if (!t) return { month: null, year: null, present: false };
  if (PRESENT.test(t)) return { month: null, year: null, present: true };
  const numeric = t.match(/^(\d{1,2})\s*[/.-]\s*(\d{4})$/);
  if (numeric && +numeric[1] >= 1 && +numeric[1] <= 12) return { month: +numeric[1] - 1, year: +numeric[2], present: false };
  const year = t.match(/\b(19|20)\d{2}\b/)?.[0] ?? t.match(/['’](\d{2})\b/)?.[1];
  const month = MONTHS.findIndex((m) => new RegExp(`\\b${m}`, "i").test(t));
  if (!year && month < 0) return null;
  return {
    month: month >= 0 ? month : null,
    year: year ? (year.length === 2 ? 2000 + +year : +year) : null,
    present: false,
  };
}

export function formatMonthYear(v: MonthYear): string {
  if (v.present) return "Present";
  if (v.year === null) return v.month !== null ? MONTHS[v.month] : "";
  return v.month !== null ? `${MONTHS[v.month]} ${v.year}` : String(v.year);
}

/** Months since year 0, for comparing; a missing month counts as January for starts and December for ends. */
function ordinal(v: MonthYear | null, end: boolean): number | null {
  if (!v || v.year === null) return v?.present ? Number.POSITIVE_INFINITY : null;
  return v.year * 12 + (v.month ?? (end ? 11 : 0));
}

/** "End date is before start date", or null. */
export function rangeError(start: string, end: string): string | null {
  const a = ordinal(parseMonthYear(start), false);
  const b = ordinal(parseMonthYear(end), true);
  return a !== null && b !== null && b < a ? "End date is before the start date" : null;
}

const selectClass = "field w-full appearance-none rounded-xl border py-2.5 pr-9 pl-4 text-[15px] outline-none";

function Pick({ label, value, onChange, children, disabled }: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  children: React.ReactNode;
  disabled?: boolean;
}) {
  return (
    <div className="relative flex-1">
      <select aria-label={label} className={selectClass} value={value} disabled={disabled} onChange={(e) => onChange(e.target.value)}>
        {children}
      </select>
      <ChevronDown className="pointer-events-none absolute top-1/2 right-3 size-4 -translate-y-1/2 text-label-3" />
    </div>
  );
}

function years(from: number, to: number): number[] {
  return Array.from({ length: to - from + 1 }, (_, i) => to - i);
}

/**
 * Month and year pickers that store the usual resume text ("Jan 2026", "2026" or "Present"),
 * so nothing else has to change. Text it can't read is kept until the student picks a date.
 */
export function MonthYearField({
  label,
  value,
  onChange,
  allowPresent = false,
  presentLabel = "I currently work here",
  error,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  allowPresent?: boolean;
  presentLabel?: string;
  error?: string | null;
}) {
  const id = useId();
  const parsed = parseMonthYear(value);
  const v = parsed ?? { month: null, year: null, present: false };
  const now = new Date().getFullYear();
  const set = (patch: Partial<MonthYear>) => onChange(formatMonthYear({ ...v, ...patch }));

  return (
    <div className="flex flex-col gap-1.5" role="group" aria-labelledby={id}>
      <span id={id} className="pl-1 text-[13px] font-medium text-label-2">{label}</span>
      <div className="flex gap-2">
        <Pick label={`${label} month`} value={v.month === null ? "" : String(v.month)} disabled={v.present} onChange={(m) => set({ month: m === "" ? null : +m })}>
          <option value="">Month</option>
          {MONTHS.map((m, i) => (
            <option key={m} value={i}>{m}</option>
          ))}
        </Pick>
        <Pick label={`${label} year`} value={v.year === null ? "" : String(v.year)} disabled={v.present} onChange={(y) => set({ year: y === "" ? null : +y })}>
          <option value="">Year</option>
          {years(1980, now + 6).map((y) => (
            <option key={y} value={y}>{y}</option>
          ))}
        </Pick>
      </div>
      {allowPresent && (
        <label className="flex w-fit cursor-pointer items-center gap-2 pl-1 text-[13px] text-label-2 select-none">
          <input
            type="checkbox"
            className="size-4 accent-[var(--tint)]"
            checked={v.present}
            onChange={(e) => onChange(e.target.checked ? "Present" : "")}
          />
          {presentLabel}
        </label>
      )}
      {parsed === null && value.trim() && (
        <p className="pl-1 text-xs text-amber-600 dark:text-amber-400">Couldn&apos;t read “{value}”. Pick the month and year.</p>
      )}
      {error && <p className="pl-1 text-xs text-red-500">{error}</p>}
    </div>
  );
}

/** A year picker for education, where the graduation year may be in the future. */
export function YearField({ label, value, onChange, future = false }: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  future?: boolean;
}) {
  const id = useId();
  const year = value.match(/\b(19|20)\d{2}\b/)?.[0] ?? "";
  const now = new Date().getFullYear();
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="pl-1 text-[13px] font-medium text-label-2">{label}</label>
      <div className="relative">
        <select id={id} className={selectClass} value={year} onChange={(e) => onChange(e.target.value)}>
          <option value="">Year</option>
          {years(1980, now + (future ? 6 : 0)).map((y) => (
            <option key={y} value={y}>
              {y}
              {future && y > now ? " (expected)" : ""}
            </option>
          ))}
        </select>
        <ChevronDown className="pointer-events-none absolute top-1/2 right-3 size-4 -translate-y-1/2 text-label-3" />
      </div>
    </div>
  );
}
