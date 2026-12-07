"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ExternalLink, Key, Mail, Puzzle } from "lucide-react";

import { Modal } from "@/components/ui";
import { claimPopup, recallJSON, rememberJSON } from "@/lib/popups";

const STORAGE_KEY = "fi_setup_nudge";
const DAY = 86_400_000;
const SNOOZE_DAYS = 5;
const DELAY_MS = 40_000;

type Step = { text: React.ReactNode };

function Section({
  icon: Icon,
  tile,
  title,
  why,
  steps,
  action,
  href,
  onGo,
}: {
  icon: typeof Key;
  tile: string;
  title: string;
  why: string;
  steps: Step[];
  action: string;
  href: string;
  onGo: () => void;
}) {
  return (
    <section className="flex flex-col gap-3 rounded-2xl border border-separator p-4">
      <div className="flex items-center gap-3">
        <span className={`flex size-9 shrink-0 items-center justify-center rounded-xl ${tile}`}>
          <Icon className="size-4.5" />
        </span>
        <div>
          <h3 className="font-semibold text-label">{title}</h3>
          <p className="text-[13px] text-label-2">{why}</p>
        </div>
      </div>
      <ol className="flex flex-col gap-2 pl-1 text-[13.5px] leading-relaxed text-label">
        {steps.map((step, i) => (
          <li key={i} className="flex gap-2.5">
            <span className="flex size-5 shrink-0 items-center justify-center rounded-full bg-fill-strong text-[11px] font-semibold text-label-2">
              {i + 1}
            </span>
            <span>{step.text}</span>
          </li>
        ))}
      </ol>
      <Link
        href={href}
        onClick={onGo}
        className="pressable inline-flex h-9 w-fit items-center rounded-full bg-tint px-4 text-[13px] font-semibold text-white hover:bg-tint-hover"
      >
        {action}
      </Link>
    </section>
  );
}

function Out({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <a href={href} target="_blank" rel="noreferrer" className="inline-flex items-center gap-0.5 font-medium text-tint hover:underline">
      {children}
      <ExternalLink className="size-3" />
    </a>
  );
}

const COUNT = ["", "One free thing", "Two free things", "Three free things"];

/**
 * Every few days, for students still on the shared AI key, the server's mailbox or without the
 * browser extension: how to set each up (all free), and why it helps. Gone once all are done.
 */
export function SetupNudge({
  enabled,
  needsAI,
  needsEmail,
  needsExtension,
}: {
  enabled: boolean;
  needsAI: boolean;
  needsEmail: boolean;
  needsExtension: boolean;
}) {
  const [open, setOpen] = useState(false);
  const count = [needsAI, needsEmail, needsExtension].filter(Boolean).length;

  useEffect(() => {
    if (!enabled || count === 0) return;
    const memory = recallJSON<{ snoozedUntil?: number }>(STORAGE_KEY);
    if ((memory.snoozedUntil ?? 0) > Date.now()) return;
    const timer = window.setTimeout(() => {
      if (claimPopup()) setOpen(true);
    }, DELAY_MS);
    return () => window.clearTimeout(timer);
  }, [enabled, count]);

  function later() {
    rememberJSON(STORAGE_KEY, { snoozedUntil: Date.now() + SNOOZE_DAYS * DAY });
    setOpen(false);
  }

  return (
    <Modal isOpen={open} onClose={later} title="Get better results">
      <div className="mx-auto flex max-w-lg flex-col gap-4 pb-1">
        <p className="text-center text-[14px] text-label-2">
          {COUNT[count]}, a couple of minutes each, that make{count === 1 ? "s" : ""} FindIntern work much better for you.
        </p>
        {needsAI && (
          <Section
            icon={Key}
            tile="bg-violet-500/15 text-violet-500"
            title="Add your own free AI key"
            why="Tailored resumes, cover letters and match scores no longer stop when the shared daily allowance runs out."
            steps={[
              { text: <>Open <Out href="https://aistudio.google.com/apikey">Google AI Studio</Out> and sign in with your Google account.</> },
              { text: <>Click <strong>Create API key</strong> and copy it. It&apos;s free, and no card is needed.</> },
              { text: <>In <strong>Settings → AI provider</strong>, choose Google Gemini, paste the key and press <strong>Save &amp; test model</strong>.</> },
            ]}
            action="Add my AI key"
            href="/settings#ai"
            onGo={later}
          />
        )}
        {needsEmail && (
          <Section
            icon={Mail}
            tile="bg-sky-500/15 text-sky-500"
            title="Send from your own email"
            why="Applications and outreach go from your address, so recruiters reply straight to your inbox and FindIntern can track replies."
            steps={[
              { text: <>Turn on <Out href="https://myaccount.google.com/signinoptions/twosv">2-Step Verification</Out> for your Google account.</> },
              { text: <>Create an <Out href="https://myaccount.google.com/apppasswords">App Password</Out> (any name, e.g. &quot;FindIntern&quot;) and copy the 16 letters.</> },
              { text: <>In <strong>Settings → Your email account</strong>, choose Gmail, enter your address and the App Password, then press <strong>Save &amp; send test email</strong>.</> },
            ]}
            action="Connect my email"
            href="/settings#email"
            onGo={later}
          />
        )}
        {needsExtension && (
          <Section
            icon={Puzzle}
            tile="bg-emerald-500/15 text-emerald-600"
            title="Add the browser extension"
            why="On company application forms it types your prepared answers and attaches your tailored resume in one click. It also saves your LeetCode stats."
            steps={[
              { text: <>In <strong>Settings → Extension</strong>, press <strong>Download the extension</strong> and unzip it.</> },
              { text: <>Open <code>chrome://extensions</code>, turn on <strong>Developer mode</strong>, click <strong>Load unpacked</strong> and pick the folder.</> },
              { text: <>Generate a token on the same page and paste it into the FindIntern icon in your toolbar.</> },
            ]}
            action="Get the extension"
            href="/settings#extension"
            onGo={later}
          />
        )}
        <button type="button" onClick={later} className="mx-auto text-[13px] text-label-3 hover:text-label">
          Remind me later
        </button>
      </div>
    </Modal>
  );
}
