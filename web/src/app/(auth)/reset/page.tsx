"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { ArrowRight } from "lucide-react";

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
        <h1 className="text-xl font-bold tracking-tight text-zinc-900 dark:text-white">
          Choose a new password
        </h1>
        <p className="mt-1 text-xs text-zinc-500 leading-relaxed">
          Enter the 6-digit code we sent you. Active sessions on other devices will be terminated.
        </p>
      </div>

      {error && <Alert tone="error">{error}</Alert>}

      <Input
        label="Email"
        type="email"
        required
        value={email}
        onChange={(e) => setEmail(e.target.value)}
      />

      <Input
        label="Verification code"
        inputMode="numeric"
        autoComplete="one-time-code"
        pattern="\d{6}"
        maxLength={6}
        required
        placeholder="123456"
        className="[&_input]:text-center [&_input]:font-mono [&_input]:tracking-[0.3em]"
        value={code}
        onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
      />

      <Input
        label="New password"
        type="password"
        autoComplete="new-password"
        minLength={8}
        required
        hint="At least 8 characters"
        placeholder="••••••••"
        value={password}
        onChange={(e) => setPassword(e.target.value)}
      />

      <div className="pt-2">
        <Button
          type="submit"
          className="w-full"
          loading={pending}
          disabled={code.length !== 6}
          icon={<ArrowRight className="size-4" />}
        >
          Reset password
        </Button>
      </div>

      <p className="pt-1 text-center text-xs text-zinc-500">
        Didn&apos;t receive a code?{" "}
        <Link href="/forgot" className="font-semibold text-zinc-900 hover:underline dark:text-white">
          Request again
        </Link>
      </p>
    </form>
  );
}
