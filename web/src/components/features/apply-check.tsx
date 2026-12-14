"use client";

import { useCallback, useEffect, useState } from "react";

import { Button, Modal, useAction } from "@/components/ui";
import { api } from "@/lib/api";
import { APPLICATIONS_CHANGED } from "@/lib/applications";
import type { Application } from "@/lib/types";

const KEY = "fi_pending_apply";
const ASK_FOR = 3 * 24 * 60 * 60 * 1000; // after that the dashboard's "Needs you" list is enough

type Pending = { id: string; role: string; company: string; site: string; at: number };

/** Remember an application the student finishes on another site, to ask about it when they
 *  come back. Call it in the same tap that opens the other site. */
export function rememberHandoff(app: Pick<Pending, "id" | "role" | "company" | "site">) {
  try {
    localStorage.setItem(KEY, JSON.stringify({ ...app, at: Date.now() }));
  } catch {
    // Private mode: the student can still mark it from Applications.
  }
}

function read(): Pending | null {
  try {
    const p = JSON.parse(localStorage.getItem(KEY) ?? "null") as Pending | null;
    return p && Date.now() - p.at < ASK_FOR ? p : null;
  } catch {
    return null;
  }
}

/** "Did you apply?" when the student returns from applying elsewhere (Internshala and other
 *  sites FindIntern can't submit to). One tap records it, so they never fill in a tracker. */
export function ApplyCheck({ enabled }: { enabled: boolean }) {
  const [pending, setPending] = useState<Pending | null>(null);
  const act = useAction();

  const check = useCallback(() => {
    if (document.visibilityState !== "visible") return;
    const p = read();
    // Give the other site a moment: a quick switch back isn't a finished application.
    if (p && Date.now() - p.at > 20_000) setPending(p);
  }, []);

  useEffect(() => {
    if (!enabled) return;
    const first = window.setTimeout(check, 1200);
    document.addEventListener("visibilitychange", check);
    window.addEventListener("focus", check);
    return () => {
      window.clearTimeout(first);
      document.removeEventListener("visibilitychange", check);
      window.removeEventListener("focus", check);
    };
  }, [enabled, check]);

  const close = () => {
    localStorage.removeItem(KEY);
    setPending(null);
  };

  const answer = (action: "applied" | "skip" | null) => {
    if (!pending) return;
    if (action === null) {
      // Not yet: ask again next time they come back from the other site.
      localStorage.setItem(KEY, JSON.stringify({ ...pending, at: Date.now() }));
      setPending(null);
      return;
    }
    // The pop-up closes on the tap and the answer saves behind it. If it doesn't save, the
    // pop-up comes back with the reason, so the answer isn't lost.
    const asked = pending;
    close();
    void act
      .run(async () => {
        try {
          return await api<Application>(`/applications/${asked.id}/mark`, { json: { action } });
        } catch (err) {
          // Already marked from another tab or the email link: nothing left to ask.
          const app = await api<Application>(`/applications/${asked.id}`).catch(() => null);
          if (app && app.status !== "needs_action") return app;
          throw err;
        }
      })
      .then((done) => {
        if (done === undefined) {
          localStorage.setItem(KEY, JSON.stringify(asked));
          setPending(asked);
          return;
        }
        window.dispatchEvent(new Event(APPLICATIONS_CHANGED));
      });
  };

  if (!pending) return null;
  return (
    <Modal isOpen onClose={() => answer(null)} title="Did you apply?">
      <div className="mx-auto flex max-w-md flex-col gap-4 pb-1">
        <p className="text-center text-[15px] text-label-2">
          <span className="font-semibold text-label">{pending.role}</span> at {pending.company}, on {pending.site}
        </p>
        {act.error && <p className="text-center text-sm text-red-600 dark:text-red-400">{act.error}</p>}
        <Button className="w-full" loading={act.pending} onClick={() => answer("applied")}>
          Yes, I applied
        </Button>
        <div className="grid grid-cols-2 gap-2">
          <Button variant="secondary" onClick={() => answer(null)}>
            Not yet
          </Button>
          <Button variant="ghost" disabled={act.pending} onClick={() => answer("skip")}>
            Not for me
          </Button>
        </div>
      </div>
    </Modal>
  );
}
