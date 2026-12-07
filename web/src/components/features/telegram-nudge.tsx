"use client";

import { useEffect, useState } from "react";
import { Send, X } from "lucide-react";

import { Button, useAction } from "@/components/ui";
import { api } from "@/lib/api";
import type { Settings } from "@/lib/types";

const DISMISSED_KEY = "fi_telegram_nudge_dismissed";

/** One tap to get three picks every morning on Telegram, so the student doesn't have to come
 *  back to the site to find new internships. Hidden once linked or dismissed. */
export function TelegramNudge() {
  const [show, setShow] = useState(false);
  const [linkUrl, setLinkUrl] = useState<string | null>(null);
  const link = useAction();

  useEffect(() => {
    if (localStorage.getItem(DISMISSED_KEY)) return;
    api<Settings>("/settings")
      .then((s) => setShow(s.telegram_available && !s.telegram_connected))
      .catch(() => undefined);
  }, []);

  if (!show) return null;

  async function connect() {
    const res = await link.run(() => api<{ url: string }>("/settings/telegram/link", { method: "POST" }));
    if (res) {
      setLinkUrl(res.url);
      window.open(res.url, "_blank", "noopener");
    }
  }

  function dismiss() {
    localStorage.setItem(DISMISSED_KEY, "1");
    setShow(false);
  }

  return (
    <div className="flex items-center gap-3 rounded-2xl border border-separator px-4 py-3">
      <Send className="size-5 shrink-0 text-tint" />
      <p className="min-w-0 flex-1 text-sm text-label-2">
        {linkUrl ? (
          <>
            In Telegram, tap <strong>Start</strong>.{" "}
            <a href={linkUrl} target="_blank" rel="noreferrer" className="font-medium text-tint">
              Open Telegram again
            </a>
          </>
        ) : (
          <>Get your 3 best new matches every morning on Telegram.</>
        )}
        {link.error && <span className="block text-xs text-red-500">{link.error}</span>}
      </p>
      {!linkUrl && (
        <Button size="sm" loading={link.pending} onClick={connect}>
          Connect
        </Button>
      )}
      <button type="button" onClick={dismiss} aria-label="Dismiss" className="text-label-3 hover:text-label">
        <X className="size-4" />
      </button>
    </div>
  );
}
