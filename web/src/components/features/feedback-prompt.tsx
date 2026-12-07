"use client";

import { useEffect, useState } from "react";
import {
  CheckCircle2,
  Gauge,
  Link2Off,
  MailQuestion,
  PencilLine,
  SearchX,
  Target,
} from "lucide-react";

import { Button, Modal, cx } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { claimPopup } from "@/lib/popups";
import type { FeedbackTopic } from "@/lib/types";

const STORAGE_KEY = "fi_feedback";
const DAY = 86_400_000;
const SNOOZE_DAYS = 14; // "Not now"
const ASK_AGAIN_DAYS = 60; // after an answer
const MIN_DAYS_USED = 2; // never ask on a first visit
const DELAY_MS = 25_000; // let the page be used before asking

export const TOPICS: { value: FeedbackTopic; label: string; icon: typeof SearchX }[] = [
  { value: "too_few_jobs", label: "Too few jobs for my field", icon: SearchX },
  { value: "no_replies", label: "I apply but never hear back", icon: MailQuestion },
  { value: "matches_off", label: "Matches don't fit me", icon: Target },
  { value: "stale_listings", label: "Closed or repeated listings", icon: Link2Off },
  { value: "slow_or_confusing", label: "It's slow or confusing", icon: Gauge },
  { value: "something_else", label: "Something else", icon: PencilLine },
];

type Memory = { days: string[]; snoozedUntil?: number; answeredAt?: number };

function recall(): Memory {
  try {
    const parsed = JSON.parse(window.localStorage.getItem(STORAGE_KEY) ?? "{}") as Partial<Memory>;
    return { ...parsed, days: Array.isArray(parsed.days) ? parsed.days : [] };
  } catch {
    return { days: [] };
  }
}

function remember(memory: Memory) {
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(memory));
  } catch {
    // Storage blocked: the question may come back, which is harmless.
  }
}

/**
 * Two quick questions for signed-in students: what gets in their way most, then (optionally)
 * what to build or fix. Asked only after a couple of days of use, never twice in a short while,
 * and "Not now" really means not now.
 */
export function FeedbackPrompt({ enabled }: { enabled: boolean }) {
  const [open, setOpen] = useState(false);
  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [topic, setTopic] = useState<FeedbackTopic | null>(null);
  const [note, setNote] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!enabled) return;
    const memory = recall();
    const today = new Date().toISOString().slice(0, 10);
    if (!memory.days.includes(today)) memory.days = [...memory.days, today].slice(-10);
    remember(memory);
    const now = Date.now();
    const due =
      memory.days.length >= MIN_DAYS_USED &&
      (memory.snoozedUntil ?? 0) < now &&
      (memory.answeredAt ?? 0) < now - ASK_AGAIN_DAYS * DAY;
    if (!due) return;
    const timer = window.setTimeout(() => {
      if (claimPopup()) setOpen(true);
    }, DELAY_MS);
    return () => window.clearTimeout(timer);
  }, [enabled]);

  function notNow() {
    remember({ ...recall(), snoozedUntil: Date.now() + SNOOZE_DAYS * DAY });
    setOpen(false);
  }

  async function send() {
    if (!topic) return;
    setSending(true);
    setError(null);
    try {
      await api("/feedback", { json: { topic, note: note.trim(), page: window.location.pathname } });
      remember({ ...recall(), answeredAt: Date.now(), snoozedUntil: undefined });
      setStep(3);
      window.setTimeout(() => setOpen(false), 2200);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSending(false);
    }
  }

  return (
    <Modal isOpen={open} onClose={step === 3 ? () => setOpen(false) : notNow} title="Help us improve FindIntern">
      <div className="mx-auto flex max-w-md flex-col gap-4 pb-1">
        {step === 1 && (
          <>
            <div>
              <p className="text-[12.5px] font-semibold text-tint">Question 1 of 2</p>
              <h3 className="mt-1 text-lg font-semibold text-label">What gets in your way most right now?</h3>
              <p className="mt-0.5 text-[13px] text-label-3">Pick one. It tells us what to fix first.</p>
            </div>
            <div role="radiogroup" aria-label="What gets in your way most" className="flex flex-col gap-2">
              {TOPICS.map(({ value, label, icon: Icon }) => (
                <button
                  key={value}
                  type="button"
                  role="radio"
                  aria-checked={topic === value}
                  onClick={() => {
                    setTopic(value);
                    setStep(2);
                  }}
                  className={cx(
                    "pressable flex items-center gap-3 rounded-xl border px-3.5 py-2.5 text-left text-[14px] transition-colors",
                    topic === value ? "border-tint bg-tint/10 text-label" : "field text-label hover:border-tint/50",
                  )}
                >
                  <Icon className="size-4 shrink-0 text-label-3" />
                  {label}
                </button>
              ))}
            </div>
            <button type="button" onClick={notNow} className="mx-auto text-[13px] text-label-3 hover:text-label">
              Not now
            </button>
          </>
        )}

        {step === 2 && (
          <>
            <div>
              <p className="text-[12.5px] font-semibold text-tint">Question 2 of 2</p>
              <h3 className="mt-1 text-lg font-semibold text-label">What should we build or fix next?</h3>
              <p className="mt-0.5 text-[13px] text-label-3">Optional. A sentence is plenty.</p>
            </div>
            <textarea
              aria-label="What should we build or fix next"
              className="field min-h-28 w-full rounded-xl border px-3.5 py-2.5 text-[14px] leading-relaxed outline-none"
              maxLength={1000}
              placeholder={
                topic === "too_few_jobs" ? "Which roles, fields or cities are missing?" : "Tell us in your own words…"
              }
              value={note}
              onChange={(e) => setNote(e.target.value)}
            />
            {error && <p className="text-[13px] text-red-600 dark:text-red-400">{error}</p>}
            <div className="flex items-center justify-between gap-2">
              <button type="button" onClick={() => setStep(1)} className="text-[13px] text-label-3 hover:text-label">
                Back
              </button>
              <Button size="sm" loading={sending} onClick={() => void send()}>
                {note.trim() ? "Send" : "Send without a note"}
              </Button>
            </div>
          </>
        )}

        {step === 3 && (
          <div className="flex flex-col items-center gap-2 py-6 text-center">
            <CheckCircle2 className="size-9 text-emerald-500" />
            <p className="text-[15px] font-semibold text-label">Thank you!</p>
            <p className="text-[13px] text-label-3">We read every answer.</p>
          </div>
        )}
      </div>
    </Modal>
  );
}
