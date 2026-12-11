"use client";

import { useState } from "react";
import { ExternalLink } from "lucide-react";

import { Button, Card } from "@/components/ui";
import { api } from "@/lib/api";
import { APPLICATIONS_CHANGED } from "@/lib/applications";
import { applySite } from "@/lib/format";
import type { Application } from "@/lib/types";

/** Applications the student finishes on another site (Internshala and the like), with one tap
 *  each to say whether they applied. Works on any device, unlike the "Did you apply?" pop-up,
 *  which only knows the last site opened in this browser. */
export function DidYouApply({ items, onDone }: { items: Application[]; onDone: (id: string) => void }) {
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const answer = async (app: Application, action: "applied" | "skip") => {
    setBusy(app.id);
    setError(null);
    try {
      await api<Application>(`/applications/${app.id}/mark`, { json: { action } });
    } catch (err) {
      // Already answered in another tab or from the email: nothing left to ask.
      const now = await api<Application>(`/applications/${app.id}`).catch(() => null);
      if (!now || now.status === "needs_action") {
        setError(err instanceof Error ? err.message : "Something went wrong.");
        setBusy(null);
        return;
      }
    }
    setBusy(null);
    window.dispatchEvent(new Event(APPLICATIONS_CHANGED));
    onDone(app.id);
  };

  if (items.length === 0) return null;
  return (
    <section aria-labelledby="did-you-apply" className="flex flex-col gap-3">
      <div>
        <h2 id="did-you-apply" className="text-lg font-semibold text-label">
          Did you apply?
        </h2>
        <p className="mt-0.5 text-sm text-label-2">
          FindIntern got these ready for you to send on another site. One tap keeps your list right.
        </p>
      </div>
      {error && <p className="text-sm text-red-600 dark:text-red-400">{error}</p>}
      <div className="flex flex-col gap-2">
        {items.map((app) => (
          <Card key={app.id} className="flex flex-col gap-3 p-4">
            <div className="min-w-0">
              <p className="font-semibold break-words text-label">{app.job.role}</p>
              <p className="text-sm break-words text-label-2">
                {app.job.company} · on {applySite(app.job)}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Button size="sm" loading={busy === app.id} disabled={busy !== null} onClick={() => void answer(app, "applied")}>
                Yes, I applied
              </Button>
              <Button size="sm" variant="ghost" disabled={busy !== null} onClick={() => void answer(app, "skip")}>
                Not for me
              </Button>
              {(app.job.apply_url || app.job.url) && (
                <a
                  href={app.job.apply_url || app.job.url}
                  target="_blank"
                  rel="noreferrer"
                  className="ml-auto inline-flex items-center gap-1 text-sm font-medium text-tint"
                >
                  Apply now <ExternalLink className="size-3.5" />
                </a>
              )}
            </div>
          </Card>
        ))}
      </div>
    </section>
  );
}
