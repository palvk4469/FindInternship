"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Alert, Button, useAction } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import type { Message } from "@/lib/types";

type Preview = { action: "applied" | "skip"; role: string; company: string; status: string };

/** Landing page for links in hand-off emails. Email scanners open links automatically, so
 *  nothing changes until the student presses the button. */
export default function ActionPage() {
  const [token, setToken] = useState("");
  const [preview, setPreview] = useState<Preview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const confirm = useAction();

  useEffect(() => {
    const t = new URLSearchParams(window.location.search).get("token") ?? "";
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setToken(t);
    if (!t) { setError("This link is incomplete."); return; }
    api<Preview>("/actions/preview", { json: { token: t } }).then(setPreview).catch((err) => setError(errorMessage(err)));
  }, []);

  return (
    <div className="flex flex-1 flex-col items-center justify-center bg-zinc-50 px-4 py-12 dark:bg-zinc-950">
      <Link href="/" className="mb-8 text-lg font-semibold">FindIntern</Link>
      <div className="flex w-full max-w-sm flex-col gap-4 rounded-2xl border border-zinc-200 bg-white p-8 shadow-sm dark:border-zinc-800 dark:bg-zinc-900">
        {error && <Alert tone="error">{error}</Alert>}
        {preview && !confirm.success && (
          <>
            <h1 className="text-xl font-semibold">{preview.action === "applied" ? "Mark as applied?" : "Skip this job?"}</h1>
            <p className="text-sm text-zinc-600 dark:text-zinc-400">{preview.role} at {preview.company}</p>
            {confirm.error && <Alert tone="error">{confirm.error}</Alert>}
            <Button loading={confirm.pending} onClick={() => confirm.run(() => api<Message>("/actions/confirm", { json: { token } }), (r) => r.message)}>
              {preview.action === "applied" ? "Yes, I applied" : "Yes, skip it"}
            </Button>
          </>
        )}
        {confirm.success && <Alert tone="success">{confirm.success}</Alert>}
        <Link href="/applications" className="text-center text-sm text-zinc-500 underline">Open my applications</Link>
      </div>
    </div>
  );
}
