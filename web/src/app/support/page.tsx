import type { Metadata } from "next";

import { SupportBoard } from "@/components/features/support-board";
import { SiteFooter, SiteHeader } from "@/components/site-chrome";

export const metadata: Metadata = {
  title: "Support FindIntern",
  description:
    "FindIntern is free for every student and open source. Help it grow by starring the repo, writing a review or sharing it with your batch.",
};

export default function SupportPage() {
  return (
    <div className="flex flex-1 flex-col bg-fill">
      <SiteHeader />
      <main className="mx-auto w-full max-w-6xl flex-1 px-5 py-12">
        <p className="mb-2 text-[15px] font-semibold text-tint">Free for every student</p>
        <h1 className="text-3xl font-bold tracking-tight text-zinc-900 sm:text-4xl dark:text-white">
          Free, open source, and staying that way.
        </h1>
        <p className="mt-3 max-w-2xl leading-relaxed text-zinc-600 dark:text-zinc-400">
          No subscriptions, no paywalls and nothing to pay. If FindIntern helped you, the best way to say thanks is to help the next student find it.
        </p>

        <div className="mt-8">
          <SupportBoard />
        </div>
      </main>
      <SiteFooter />
    </div>
  );
}
