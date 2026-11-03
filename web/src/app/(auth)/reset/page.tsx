"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Alert, Button, Input, useAction } from "@/components/ui";
import { api } from "@/lib/api";
import { PENDING_EMAIL_KEY } from "@/lib/auth";

export default function ResetPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const { pending, error, run } = useAction();

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setEmail(sessionStorage.getItem(PENDING_EMAIL_KEY) ?? "");
  }, []);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const user = await run(() =>
      api("/auth/password/reset", { json: { email, code, new_password: password } }),
    );
    if (user) {
      sessionStorage.removeItem(PENDING_EMAIL_KEY);
      router.replace("/dashboard");
    }
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-4">
      <div>
        <h1 className="text-xl font-semibold">Choose a new password</h1>
        <p className="mt-1 text-sm text-zinc-500">Enter the code we emailed you. Other devices will be signed out.</p>
      </div>
      {error && <Alert tone="error">{error}</Alert>}
      <Input label="Email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
      <Input label="Code" inputMode="numeric" autoComplete="one-time-code" maxLength={6} required value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))} />
      <Input label="New password" type="password" autoComplete="new-password" minLength={8} required value={password} onChange={(e) => setPassword(e.target.value)} />
      <Button type="submit" loading={pending} disabled={code.length !== 6}>Reset password</Button>
      <Link href="/forgot" className="text-center text-sm text-zinc-500 underline">Didn&apos;t get a code?</Link>
    </form>
  );
}
