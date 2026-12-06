"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { ArrowRight } from "lucide-react";

import { GoogleAuthButton } from "@/components/features/google-auth-button";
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
        <h1 className="text-xl font-bold tracking-tight text-zinc-900 dark:text-white">
          Create your account
        </h1>
        <p className="mt-1 text-xs text-zinc-500">
          Free and open source. Your resumes and data stay on the server running FindIntern.
        </p>
      </div>

      {error && <Alert tone="error">{error}</Alert>}

      <GoogleAuthButton />

      <Input
        label="Email"
        type="email"
        autoComplete="email"
        required
        placeholder="you@example.com"
        value={email}
        onChange={(e) => setEmail(e.target.value)}
      />

      <Input
        label="Password"
        type="password"
        autoComplete="new-password"
        required
        minLength={8}
        hint="At least 8 characters."
        placeholder="••••••••"
        value={password}
        onChange={(e) => setPassword(e.target.value)}
      />

      <div className="pt-2">
        <Button
          type="submit"
          className="w-full"
          loading={pending}
          icon={<ArrowRight className="size-4" />}
        >
          Create account
        </Button>
      </div>

      <p className="text-center text-xs text-zinc-500">
        <Link href="/privacy" className="underline hover:text-zinc-800 dark:hover:text-zinc-200">
          How your data is handled
        </Link>
      </p>

      <p className="pt-1 text-center text-xs text-zinc-500">
        Already have an account?{" "}
        <Link
          href="/login"
          className="font-semibold text-zinc-900 hover:underline dark:text-white"
        >
          Sign in
        </Link>
      </p>
    </form>
  );
}
