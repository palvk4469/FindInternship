"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Alert, Button, Input, useAction } from "@/components/ui";
import { ApiError, api } from "@/lib/api";
import { PENDING_EMAIL_KEY, nextPath } from "@/lib/auth";
import type { User } from "@/lib/types";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const { pending, error, run } = useAction();

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const user = await run(async () => {
      try {
        return await api<User>("/auth/login", { json: { email, password } });
      } catch (err) {
        if (err instanceof ApiError && err.message === "email_not_verified") {
          sessionStorage.setItem(PENDING_EMAIL_KEY, email.trim().toLowerCase());
          router.push("/verify");
          return undefined;
        }
        throw err;
      }
    });
    if (user) {
      const done = Object.values(user.onboarding).every(Boolean);
      router.replace(nextPath(done ? "/dashboard" : "/onboarding"));
    }
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-4">
      <h1 className="text-xl font-semibold">Welcome back</h1>
      {error && <Alert tone="error">{error}</Alert>}
      <Input label="Email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
      <Input label="Password" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
      <div className="-mt-2 text-right text-sm">
        <Link href="/forgot" className="text-zinc-500 underline">Forgot password?</Link>
      </div>
      <Button type="submit" loading={pending}>Log in</Button>
      <p className="text-center text-sm text-zinc-500">
        New here? <Link href="/signup" className="font-medium text-zinc-900 underline dark:text-white">Create an account</Link>
      </p>
    </form>
  );
}
