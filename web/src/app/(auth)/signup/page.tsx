"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Alert, Button, Input, useAction } from "@/components/ui";
import { api } from "@/lib/api";
import { PENDING_EMAIL_KEY } from "@/lib/auth";

export default function SignupPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const { pending, error, run } = useAction();

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const ok = await run(() => api("/auth/signup", { json: { email, password } }));
    if (ok !== undefined) {
      sessionStorage.setItem(PENDING_EMAIL_KEY, email.trim().toLowerCase());
      router.push("/verify");
    }
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-4">
      <div>
        <h1 className="text-xl font-semibold">Create your account</h1>
        <p className="mt-1 text-sm text-zinc-500">Free and open source. Your data stays on your machine.</p>
      </div>
      {error && <Alert tone="error">{error}</Alert>}
      <Input label="Email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
      <Input
        label="Password"
        type="password"
        autoComplete="new-password"
        required
        minLength={8}
        hint="At least 8 characters."
        value={password}
        onChange={(e) => setPassword(e.target.value)}
      />
      <Button type="submit" loading={pending}>Continue</Button>
      <p className="text-center text-sm text-zinc-500">
        Already have an account? <Link href="/login" className="font-medium text-zinc-900 underline dark:text-white">Log in</Link>
      </p>
    </form>
  );
}
