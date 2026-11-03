"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Alert, Button, Input, useAction } from "@/components/ui";
import { api } from "@/lib/api";
import { PENDING_EMAIL_KEY } from "@/lib/auth";

export default function ForgotPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const { pending, error, run } = useAction();

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const ok = await run(() => api("/auth/password/forgot", { json: { email } }));
    if (ok !== undefined) {
      sessionStorage.setItem(PENDING_EMAIL_KEY, email.trim().toLowerCase());
      router.push("/reset");
    }
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-4">
      <div>
        <h1 className="text-xl font-semibold">Reset your password</h1>
        <p className="mt-1 text-sm text-zinc-500">We&apos;ll email you a code to set a new password.</p>
      </div>
      {error && <Alert tone="error">{error}</Alert>}
      <Input label="Email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
      <Button type="submit" loading={pending}>Send code</Button>
      <Link href="/login" className="text-center text-sm text-zinc-500 underline">Back to login</Link>
    </form>
  );
}
