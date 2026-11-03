"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Alert, Button, Input, useAction } from "@/components/ui";
import { api } from "@/lib/api";
import { PENDING_EMAIL_KEY } from "@/lib/auth";

const RESEND_SECONDS = 60;

export default function VerifyPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [cooldown, setCooldown] = useState(RESEND_SECONDS);
  const verify = useAction();
  const resend = useAction();

  useEffect(() => {
    // sessionStorage is only available in the browser, so this can't be initial state.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setEmail(sessionStorage.getItem(PENDING_EMAIL_KEY) ?? "");
  }, []);

  useEffect(() => {
    if (cooldown <= 0) return;
    const t = setTimeout(() => setCooldown((c) => c - 1), 1000);
    return () => clearTimeout(t);
  }, [cooldown]);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const user = await verify.run(() => api("/auth/verify", { json: { email, code } }));
    if (user) {
      sessionStorage.removeItem(PENDING_EMAIL_KEY);
      router.replace("/onboarding");
    }
  }

  async function resendCode() {
    await resend.run(() => api("/auth/resend", { json: { email } }), "A new code is on its way.");
    setCooldown(RESEND_SECONDS);
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-4">
      <div>
        <h1 className="text-xl font-semibold">Check your email</h1>
        <p className="mt-1 text-sm text-zinc-500">
          {email ? <>We sent a 6-digit code to <strong className="text-zinc-900 dark:text-white">{email}</strong>.</> : "Enter the 6-digit code we emailed you."}
        </p>
      </div>
      {verify.error && <Alert tone="error">{verify.error}</Alert>}
      {resend.success && <Alert tone="success">{resend.success}</Alert>}
      {!email && <Input label="Email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />}
      <Input
        label="Verification code"
        inputMode="numeric"
        autoComplete="one-time-code"
        pattern="\d{6}"
        maxLength={6}
        required
        className="[&_input]:text-center [&_input]:text-2xl [&_input]:tracking-[0.5em]"
        value={code}
        onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
      />
      <Button type="submit" loading={verify.pending} disabled={code.length !== 6}>Verify email</Button>
      <div className="flex items-center justify-between text-sm">
        <button type="button" className="text-zinc-500 underline disabled:no-underline disabled:opacity-60" disabled={cooldown > 0 || !email || resend.pending} onClick={resendCode}>
          {cooldown > 0 ? `Resend code in ${cooldown}s` : "Resend code"}
        </button>
        <Link href="/signup" className="text-zinc-500 underline">Change email</Link>
      </div>
    </form>
  );
}
