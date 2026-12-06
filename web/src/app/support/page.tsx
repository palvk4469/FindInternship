import type { Metadata } from "next";

import { SupportBoard } from "@/components/features/support-board";
import { SiteFooter, SiteHeader } from "@/components/site-chrome";

export const metadata: Metadata = {
  title: "Support FindIntern",
  description:
    "FindIntern is free and open source. Help cover domain, hosting, and shared AI key costs—or support for free by starring the repo and sharing.",
};

export default function SupportPage() {
  return (
    <div className="flex flex-1 flex-col bg-fill">
      <SiteHeader />
      <main className="mx-auto w-full max-w-6xl flex-1 px-5 py-12">
        <p className="mb-2 text-[15px] font-semibold text-tint">Keep it running</p>
        <h1 className="text-3xl font-bold tracking-tight text-zinc-900 sm:text-4xl dark:text-white">
          Free and open source. Help fund the domain, hosting &amp; AI.
        </h1>
        <p className="mt-3 max-w-2xl leading-relaxed text-zinc-600 dark:text-zinc-400">
          Every feature stays free—no subscriptions or paywalls. Voluntary contributions go straight toward the domain, server hosting, and shared AI API quota, and a GitHub star helps just as much.
        </p>

        <div className="mt-8">
          <SupportBoard />
        </div>
      </main>
      <SiteFooter />
    </div>
  );
}
