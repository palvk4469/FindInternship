"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, useSyncExternalStore } from "react";
import { ArrowRight } from "lucide-react";

import { GoogleAuthButton } from "@/components/features/google-auth-button";
import { Alert, Button, Input, useAction } from "@/components/ui";
import { ApiError, api } from "@/lib/api";
import { PENDING_EMAIL_KEY, nextPath } from "@/lib/auth";
import type { User } from "@/lib/types";

const subscribeNoop = () => () => {};

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const oauthError = useSyncExternalStore(
    subscribeNoop,
    () => new URLSearchParams(window.location.search).get("error"),
    () => null,
  );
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
      // Onboarding is only for students with nothing to match on yet.
      const started = user.onboarding.resumes || user.onboarding.preferences;
      router.replace(nextPath(started ? "/dashboard" : "/onboarding"));
    }
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-4">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-zinc-900 dark:text-white">
          Welcome back
        </h1>
        <p className="mt-1 text-xs text-zinc-500">
          Sign in to check your matches and review applications.
        </p>
      </div>

      {(error || oauthError) && <Alert tone="error">{error ?? oauthError}</Alert>}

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

      <div className="flex flex-col gap-1.5">
        <Input
          label="Password"
          type="password"
          autoComplete="current-password"
          required
          placeholder="••••••••"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        <Link
          href="/forgot"
          className="w-fit self-end text-xs text-zinc-500 underline hover:text-zinc-900 dark:hover:text-zinc-300"
        >
          Forgot password?
        </Link>
      </div>

      <div className="pt-2">
        <Button
          type="submit"
          className="w-full"
          loading={pending}
          icon={<ArrowRight className="size-4" />}
        >
          Sign in
        </Button>
      </div>

      <p className="pt-2 text-center text-xs text-zinc-500">
        Don&apos;t have an account?{" "}
        <Link
          href="/signup"
          className="font-semibold text-zinc-900 hover:underline dark:text-white"
        >
          Create one now
        </Link>
      </p>
    </form>
  );
}
