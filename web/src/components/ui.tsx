"use client";

import { useEffect, useId, useState } from "react";
import { AlertCircle, AlertTriangle, CheckCircle2, ChevronDown, Info, Loader2, X } from "lucide-react";

export function cx(...classes: (string | false | null | undefined)[]) {
  return classes.filter(Boolean).join(" ");
}

type ButtonProps = React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "ghost" | "danger" | "outline";
  size?: "sm" | "md" | "lg";
  loading?: boolean;
  icon?: React.ReactNode;
};

/** Capsule buttons: a filled tint for the main action, glass for the rest. */
export function Button({
  variant = "primary",
  size = "md",
  loading,
  icon,
  className,
  children,
  disabled,
  ...rest
}: ButtonProps) {
  return (
    <button
      className={cx(
        "pressable relative inline-flex items-center justify-center gap-2 rounded-full whitespace-nowrap select-none",
        "disabled:cursor-not-allowed disabled:opacity-45",
        size === "sm" && "h-8 px-3.5 text-[13px]",
        size === "md" && "h-10 px-5 text-[15px]",
        size === "lg" && "h-12 px-6 text-[17px]",
        variant === "primary" &&
          "bg-tint font-semibold text-white shadow-[inset_0_1px_0_rgb(255_255_255/0.28),0_1px_2px_rgb(0_0_0/0.12),0_6px_16px_-6px_color-mix(in_srgb,var(--tint)_60%,transparent)] hover:bg-tint-hover",
        variant === "secondary" && "glass border font-medium text-label hover:brightness-[1.03]",
        variant === "outline" && "border border-separator bg-transparent font-medium text-label hover:bg-fill",
        variant === "ghost" && "bg-transparent font-medium text-zinc-600 hover:bg-fill-strong hover:text-label dark:text-zinc-300",
        variant === "danger" &&
          "bg-red-500 font-semibold text-white shadow-[inset_0_1px_0_rgb(255_255_255/0.25),0_1px_2px_rgb(0_0_0/0.12)] hover:bg-red-600",
        className,
      )}
      disabled={disabled || loading}
      {...rest}
    >
      {loading ? <Loader2 className="size-4 shrink-0 animate-spin" /> : icon ? <span className="shrink-0">{icon}</span> : null}
      {children}
    </button>
  );
}

const inputClass = "field w-full rounded-xl border px-4 py-2.5 text-[15px] outline-none disabled:opacity-60";
const labelClass = "pl-1 text-[13px] font-medium text-label-2";

type FieldProps = { label: string; hint?: string; error?: string; className?: string };

export function Input({ label, hint, error, className, ...rest }: FieldProps & React.InputHTMLAttributes<HTMLInputElement>) {
  const id = useId();
  return (
    <div className={cx("flex flex-col gap-1.5", className)}>
      <label htmlFor={id} className={labelClass}>{label}</label>
      <input id={id} className={cx(inputClass, error && "border-red-500/60 focus:border-red-500")} aria-invalid={!!error} {...rest} />
      {error ? <p className="pl-1 text-xs text-red-500">{error}</p> : hint && <p className="pl-1 text-xs text-label-3">{hint}</p>}
    </div>
  );
}

export function Textarea({ label, hint, className, ...rest }: FieldProps & React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
  const id = useId();
  return (
    <div className={cx("flex flex-col gap-1.5", className)}>
      <label htmlFor={id} className={labelClass}>{label}</label>
      <textarea id={id} className={cx(inputClass, "min-h-24 leading-relaxed")} {...rest} />
      {hint && <p className="pl-1 text-xs text-label-3">{hint}</p>}
    </div>
  );
}

export function Select({ label, hint, className, children, ...rest }: FieldProps & React.SelectHTMLAttributes<HTMLSelectElement>) {
  const id = useId();
  return (
    <div className={cx("flex flex-col gap-1.5", className)}>
      <label htmlFor={id} className={labelClass}>{label}</label>
      <div className="relative">
        <select id={id} className={cx(inputClass, "appearance-none pr-10")} {...rest}>{children}</select>
        <ChevronDown className="pointer-events-none absolute top-1/2 right-3.5 size-4 -translate-y-1/2 text-label-3" />
      </div>
      {hint && <p className="pl-1 text-xs text-label-3">{hint}</p>}
    </div>
  );
}

/** An iOS-style switch. The knob stretches while pressed and springs across. */
export function Toggle({ label, hint, checked, onChange }: { label: string; hint?: string; checked: boolean; onChange: (v: boolean) => void }) {
  return (
    <label className="flex cursor-pointer items-start justify-between gap-4 select-none">
      <span className="flex flex-col">
        <span className="text-[15px] font-medium text-label">{label}</span>
        {hint && <span className="mt-0.5 text-xs leading-relaxed text-label-3">{hint}</span>}
      </span>
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        onClick={() => onChange(!checked)}
        className={cx(
          "group relative mt-0.5 h-[31px] w-[51px] shrink-0 rounded-full p-[2px] transition-colors duration-300",
          checked ? "bg-emerald-500" : "bg-[#e9e9eb] dark:bg-[#39393d]",
        )}
      >
        <span
          className={cx(
            "block h-[27px] w-[27px] rounded-full bg-white shadow-[0_3px_8px_rgb(0_0_0/0.15),0_3px_1px_rgb(0_0_0/0.06),0_0_0_0.5px_rgb(0_0_0/0.04)]",
            "transition-[transform,width] duration-500 ease-[var(--ease-bounce)] group-active:w-[33px]",
            checked && "translate-x-[20px] group-active:translate-x-[14px]",
          )}
        />
      </button>
    </label>
  );
}

export function TagInput({ label, hint, values, onChange, placeholder }: {
  label: string; hint?: string; values: string[]; onChange: (v: string[]) => void; placeholder?: string;
}) {
  const id = useId();
  const [draft, setDraft] = useState("");
  const add = (raw: string) => {
    const parts = raw.split(",").map((s) => s.trim()).filter(Boolean);
    const lower = new Set(values.map((v) => v.toLowerCase()));
    const next = [...values];
    for (const p of parts) if (!lower.has(p.toLowerCase())) { next.push(p); lower.add(p.toLowerCase()); }
    onChange(next);
    setDraft("");
  };
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className={labelClass}>{label}</label>
      <div className={cx(inputClass, "flex flex-wrap gap-1.5 px-2.5 py-2")}>
        {values.map((v) => (
          <span key={v} className="inline-flex animate-[rise_380ms_var(--ease-spring)_both] items-center gap-1.5 rounded-full bg-fill-strong py-1 pr-2 pl-3 text-[13px] font-medium text-label">
            {v}
            <button type="button" aria-label={`Remove ${v}`} className="pressable rounded-full p-0.5 text-label-3 hover:bg-fill-strong hover:text-label" onClick={() => onChange(values.filter((x) => x !== v))}>
              <X className="size-3" />
            </button>
          </span>
        ))}
        <input
          id={id}
          className="min-w-32 flex-1 bg-transparent px-1.5 py-0.5 outline-none placeholder:text-label-3"
          value={draft}
          placeholder={values.length ? "" : placeholder}
          onChange={(e) => (e.target.value.endsWith(",") ? add(e.target.value) : setDraft(e.target.value))}
          onKeyDown={(e) => {
            if (e.key === "Enter") { e.preventDefault(); if (draft.trim()) add(draft); }
            if (e.key === "Backspace" && !draft && values.length) onChange(values.slice(0, -1));
          }}
          onBlur={() => draft.trim() && add(draft)}
        />
      </div>
      {hint && <p className="pl-1 text-xs text-label-3">{hint}</p>}
    </div>
  );
}

export function Card({ title, description, icon, children, className, actions }: {
  title?: string; description?: string; icon?: React.ReactNode; children: React.ReactNode; className?: string; actions?: React.ReactNode;
}) {
  return (
    <section className={cx("glass animate-rise rounded-3xl border p-6", className)}>
      {(title || actions) && (
        <div className="mb-5 flex items-start justify-between gap-4">
          <div className="flex items-start gap-3">
            {icon && (
              <div className="flex size-8 shrink-0 items-center justify-center rounded-[10px] bg-tint/12 text-tint">{icon}</div>
            )}
            <div>
              {title && <h2 className="text-[17px] font-semibold text-label">{title}</h2>}
              {description && <p className="mt-1 text-[13px] leading-relaxed text-label-2">{description}</p>}
            </div>
          </div>
          {actions}
        </div>
      )}
      {children}
    </section>
  );
}

export function Alert({ tone = "info", children }: { tone?: "info" | "success" | "error" | "warning"; children: React.ReactNode }) {
  const Icon = tone === "success" ? CheckCircle2 : tone === "error" ? AlertCircle : tone === "warning" ? AlertTriangle : Info;
  return (
    <div
      role={tone === "error" ? "alert" : "status"}
      className={cx(
        "flex animate-rise items-start gap-2.5 rounded-2xl border p-3.5 text-[13px] leading-relaxed backdrop-blur-xl",
        tone === "info" && "border-blue-500/15 bg-blue-500/10 text-blue-800 dark:text-blue-200",
        tone === "success" && "border-emerald-500/15 bg-emerald-500/10 text-emerald-800 dark:text-emerald-200",
        tone === "error" && "border-red-500/15 bg-red-500/10 text-red-800 dark:text-red-200",
        tone === "warning" && "border-amber-500/20 bg-amber-500/10 text-amber-800 dark:text-amber-200",
      )}
    >
      <Icon className="mt-0.5 size-4 shrink-0" />
      <div className="flex-1">{children}</div>
    </div>
  );
}

export function Badge({ tone = "neutral", pulse, children }: { tone?: "neutral" | "success" | "warning" | "error" | "brand"; pulse?: boolean; children: React.ReactNode }) {
  return (
    <span
      className={cx(
        "inline-flex max-w-full min-w-0 items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11.5px] font-semibold whitespace-nowrap",
        tone === "neutral" && "bg-fill-strong text-label-2",
        tone === "success" && "bg-emerald-500/14 text-emerald-700 dark:text-emerald-300",
        tone === "warning" && "bg-amber-500/16 text-amber-700 dark:text-amber-300",
        tone === "error" && "bg-red-500/14 text-red-700 dark:text-red-300",
        tone === "brand" && "bg-indigo-500/14 text-indigo-700 dark:text-indigo-300",
      )}
    >
      {pulse && (
        <span className="relative flex size-1.5">
          <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-current opacity-75" />
          <span className="relative inline-flex size-1.5 rounded-full bg-current" />
        </span>
      )}
      <span className="flex min-w-0 items-center gap-1.5 truncate">{children}</span>
    </span>
  );
}

/** A score ring in the style of an activity ring: it fills with a spring when it appears. */
export function ScoreGauge({ score, size = 48 }: { score: number; size?: number }) {
  const [shown, setShown] = useState(false);
  useEffect(() => {
    const frame = requestAnimationFrame(() => setShown(true));
    return () => cancelAnimationFrame(frame);
  }, []);
  const stroke = Math.max(4, Math.round(size * 0.11));
  const radius = (size - stroke) / 2;
  const circ = 2 * Math.PI * radius;
  const pct = Math.min(100, Math.max(0, score));
  const offset = circ - ((shown ? pct : 0) / 100) * circ;
  const color = score >= 80 ? "#34c759" : score >= 65 ? "#30b0c7" : score >= 45 ? "#ff9500" : "#8e8e93";

  return (
    <div className="relative inline-flex shrink-0 items-center justify-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={radius} stroke={color} strokeOpacity={0.18} strokeWidth={stroke} fill="none" />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          stroke={color}
          strokeWidth={stroke}
          strokeDasharray={circ}
          strokeDashoffset={offset}
          strokeLinecap="round"
          fill="none"
          style={{ transition: "stroke-dashoffset 1100ms var(--ease-spring)" }}
        />
      </svg>
      <span className="absolute text-[12px] font-bold tabular-nums" style={{ color, fontSize: Math.max(11, size * 0.26) }}>
        {score}
      </span>
    </div>
  );
}

/** A sheet: rises in on a spring over a softly dimmed page. */
export function Modal({ isOpen, onClose, title, children }: { isOpen: boolean; onClose: () => void; title: string; children: React.ReactNode }) {
  const titleId = useId();
  useEffect(() => {
    if (!isOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [isOpen, onClose]);
  if (!isOpen) return null;
  return (
    <div role="dialog" aria-modal="true" aria-labelledby={titleId} className="fixed inset-0 z-50 flex items-end justify-center p-3 sm:items-center sm:p-6">
      <div className="fixed inset-0 animate-fade bg-black/25 backdrop-blur-[3px] dark:bg-black/50" onClick={onClose} />
      <div className="glass-thick relative z-10 w-full max-w-3xl animate-sheet overflow-hidden rounded-[30px] border p-6">
        <div className="relative flex items-center justify-center pb-4">
          <h2 id={titleId} className="text-[17px] font-semibold text-label">{title}</h2>
          <button
            onClick={onClose}
            aria-label="Close"
            autoFocus
            className="pressable absolute right-0 flex size-8 items-center justify-center rounded-full bg-fill-strong text-label-2 hover:text-label"
          >
            <X className="size-4" strokeWidth={2.5} />
          </button>
        </div>
        <div className="max-h-[calc(100dvh-9rem)] overflow-y-auto">{children}</div>
      </div>
    </div>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return (
    <div
      className={cx(
        "animate-shimmer rounded-2xl bg-[linear-gradient(90deg,var(--fill)_0%,var(--fill-strong)_45%,var(--fill)_90%)] bg-[length:200%_100%]",
        className,
      )}
    />
  );
}

export function EmptyState({
  icon,
  title,
  description,
  action,
  className,
}: {
  icon?: React.ReactNode;
  title: string;
  description?: string;
  action?: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={cx("glass flex animate-rise flex-col items-center justify-center rounded-3xl border px-6 py-14 text-center", className)}>
      {icon && (
        <div className="flex size-14 items-center justify-center rounded-[18px] bg-tint/12 text-tint [&_svg]:size-6">
          {icon}
        </div>
      )}
      <h3 className="mt-4 text-[17px] font-semibold text-label">{title}</h3>
      {description && <p className="mt-1.5 max-w-sm text-[13px] leading-relaxed text-label-2">{description}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function useAction() {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  async function run<T>(fn: () => Promise<T>, successMessage?: string | ((r: T) => string)): Promise<T | undefined> {
    setPending(true);
    setError(null);
    setSuccess(null);
    try {
      const result = await fn();
      if (successMessage) setSuccess(typeof successMessage === "function" ? successMessage(result) : successMessage);
      return result;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
      return undefined;
    } finally {
      setPending(false);
    }
  }
  return { pending, error, success, run, setError, setSuccess };
}
