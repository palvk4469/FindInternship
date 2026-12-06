import type { Metadata } from "next";
import { Suspense } from "react";

import { OptOut } from "@/components/features/opt-out";
import { SiteFooter, SiteHeader } from "@/components/site-chrome";

export const metadata: Metadata = {
  title: "Remove your email from FindIntern",
  description: "Ask FindIntern to stop showing your hiring email to students and never email it.",
};

export default function OptOutPage() {
  return (
    <div className="flex flex-1 flex-col bg-fill">
      <SiteHeader />
      <main className="mx-auto w-full max-w-3xl flex-1 px-5 py-12">
        <p className="mb-2 text-[15px] font-semibold text-tint">
          Contact erasure
        </p>
        <h1 className="text-3xl font-bold tracking-tight text-zinc-900 sm:text-4xl dark:text-white">
          Remove your email
        </h1>
        <p className="mt-3 leading-relaxed text-zinc-600 dark:text-zinc-400">
          FindIntern shows students hiring emails that companies published themselves, in a job listing or a Hacker News
          &quot;Who is hiring?&quot; post, with a link to where it was published. It never guesses addresses. If yours is
          listed and you&apos;d rather it wasn&apos;t, remove it here: it won&apos;t be shown or emailed again, and
          students can&apos;t add it back.
        </p>
        <div className="mt-8 rounded-3xl border glass p-6 sm:p-8">
          <Suspense>
            <OptOut />
          </Suspense>
        </div>
      </main>
      <SiteFooter />
    </div>
  );
}
