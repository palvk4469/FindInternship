"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { ArrowRight } from "lucide-react";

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
        <h1 className="text-xl font-bold tracking-tight text-zinc-900 dark:text-white">
          Reset password
        </h1>
        <p className="mt-1 text-xs text-zinc-500">
          We&apos;ll send a 6-digit recovery code to your registered email address.
        </p>
      </div>

      {error && <Alert tone="error">{error}</Alert>}

      <Input
        label="Email"
        type="email"
        autoComplete="email"
        required
        placeholder="you@example.com"
        value={email}
        onChange={(e) => setEmail(e.target.value)}
      />

      <div className="pt-2">
        <Button
          type="submit"
          className="w-full"
          loading={pending}
          icon={<ArrowRight className="size-4" />}
        >
          Send recovery code
        </Button>
      </div>

      <p className="pt-2 text-center text-xs text-zinc-500">
        Remembered your password?{" "}
        <Link href="/login" className="font-semibold text-zinc-900 hover:underline dark:text-white">
          Back to sign in
        </Link>
      </p>
    </form>
  );
}
