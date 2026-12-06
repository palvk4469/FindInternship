"use client";

import { useSearchParams } from "next/navigation";
import { useState } from "react";

import { Alert, Button, Input, useAction } from "@/components/ui";
import { api } from "@/lib/api";
import type { Message } from "@/lib/types";

export function OptOut() {
  const token = useSearchParams().get("token");
  const [email, setEmail] = useState("");
  const [done, setDone] = useState<string | null>(null);
  const run = useAction();

  async function request(e: React.FormEvent) {
    e.preventDefault();
    const res = await run.run(() => api<Message>("/public/contacts/optout", { json: { email } }));
    if (res) setDone(res.message);
  }
  async function confirm() {
    const res = await run.run(() => api<Message>("/public/contacts/optout/confirm", { json: { token } }));
    if (res) setDone(res.message);
  }

  if (done) return <Alert tone="success">{done}</Alert>;
  return (
    <div className="flex flex-col gap-4">
      {token ? (
        <div><Button onClick={confirm} loading={run.pending}>Confirm: remove my email</Button></div>
      ) : (
        <form onSubmit={request} className="flex flex-col gap-4 sm:flex-row sm:items-end">
          <Input label="Your email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} className="flex-1" />
          <Button type="submit" loading={run.pending}>Send me a confirmation link</Button>
        </form>
      )}
      {run.error && <Alert tone="error">{run.error}</Alert>}
    </div>
  );
}
