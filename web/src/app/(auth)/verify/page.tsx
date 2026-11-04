"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { ArrowRight } from "lucide-react";

import { Alert, Button, Input, useAction } from "@/components/ui";
import { api } from "@/lib/api";
import { PENDING_EMAIL_KEY } from "@/lib/auth";

const RESEND_SECONDS = 60;

export default function VerifyPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [askEmail, setAskEmail] = useState(false);
  const [code, setCode] = useState("");
  const [cooldown, setCooldown] = useState(RESEND_SECONDS);
  const verify = useAction();
  const resend = useAction();

  useEffect(() => {
    // sessionStorage is only available in the browser, so this can't be initial state.
    const stored = sessionStorage.getItem(PENDING_EMAIL_KEY) ?? "";
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setEmail(stored);
    setAskEmail(!stored);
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
    await resend.run(() => api("/auth/resend", { json: { email } }), "A new verification code is on its way.");
    setCooldown(RESEND_SECONDS);
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-4">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-zinc-900 dark:text-white">
          Check your email
        </h1>
        <p className="mt-1 text-xs text-zinc-500 leading-relaxed">
          {email && !askEmail ? (
            <>
              We sent a 6-digit code to <strong className="text-zinc-900 dark:text-white font-mono">{email}</strong>.
            </>
          ) : (
            "Enter the 6-digit code we emailed you."
          )}
        </p>
      </div>

      {verify.error && <Alert tone="error">{verify.error}</Alert>}
      {resend.success && <Alert tone="success">{resend.success}</Alert>}

      {askEmail && (
        <Input
          label="Email address"
          type="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
      )}

      <Input
        label="6-digit verification code"
        inputMode="numeric"
        autoComplete="one-time-code"
        pattern="\d{6}"
        maxLength={6}
        required
        placeholder="123456"
        className="[&_input]:text-center [&_input]:text-2xl [&_input]:font-mono [&_input]:tracking-[0.4em]"
        value={code}
        onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
      />

      <div className="pt-2">
        <Button
          type="submit"
          className="w-full"
          loading={verify.pending}
          disabled={code.length !== 6}
          icon={<ArrowRight className="size-4" />}
        >
          Verify email
        </Button>
      </div>

      <div className="flex items-center justify-between text-xs text-zinc-500 pt-1">
        <button
          type="button"
          className="hover:text-zinc-900 dark:hover:text-zinc-200 underline disabled:no-underline disabled:opacity-50"
          disabled={cooldown > 0 || !email || resend.pending}
          onClick={resendCode}
        >
          {cooldown > 0 ? `Resend code (${cooldown}s)` : "Resend code"}
        </button>
        <Link href="/signup" className="hover:text-zinc-900 dark:hover:text-zinc-200 underline">
          Change email
        </Link>
      </div>
    </form>
  );
}
