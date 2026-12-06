import type { Metadata } from "next";
import { Suspense } from "react";

import { OptOut } from "@/components/features/opt-out";
import { SiteFooter, SiteLogo } from "@/components/site-chrome";

export const metadata: Metadata = {
  title: "Remove your email from FindIntern",
  description: "Ask FindIntern to stop showing your hiring email to students and never email it.",
};

export default function OptOutPage() {
  return (
    <div className="flex flex-1 flex-col bg-white dark:bg-zinc-950">
      <header className="mx-auto w-full max-w-2xl px-5 py-5"><SiteLogo /></header>
      <main className="mx-auto w-full max-w-2xl flex-1 px-5 py-8">
        <h1 className="text-3xl font-semibold tracking-tight text-zinc-900 dark:text-white">Remove your email</h1>
        <p className="mt-3 leading-relaxed text-zinc-600 dark:text-zinc-400">
          FindIntern shows students hiring emails that companies published themselves, in a job listing or a Hacker News
          &quot;Who is hiring?&quot; post, with a link to where it was published. It never guesses addresses. If yours is
          listed and you&apos;d rather it wasn&apos;t, remove it here: it won&apos;t be shown or emailed again, and
          students can&apos;t add it back.
        </p>
        <div className="mt-8"><Suspense><OptOut /></Suspense></div>
      </main>
      <SiteFooter />
    </div>
  );
}
