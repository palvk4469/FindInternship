import type { Metadata } from "next";

import { ReviewsBoard } from "@/components/features/reviews-board";
import { SiteFooter, SiteHeader } from "@/components/site-chrome";

export const metadata: Metadata = {
  title: "Student reviews & feedback",
  description:
    "Honest star ratings and reviews from verified FindIntern users—plus whether matching, resume tailoring, and outreach helped them.",
};

export default function ReviewsPage() {
  return (
    <div className="flex flex-1 flex-col bg-fill">
      <SiteHeader />
      <main className="mx-auto w-full max-w-6xl flex-1 px-5 py-12">
        <p className="mb-2 text-[15px] font-semibold text-tint">Community</p>
        <h1 className="text-3xl font-bold tracking-tight text-zinc-900 sm:text-4xl dark:text-white">
          Student reviews &amp; feedback
        </h1>
        <p className="mt-3 max-w-2xl leading-relaxed text-zinc-600 dark:text-zinc-400">
          Verified users can leave one honest review, say whether FindIntern helped their search, and mark helpful reviews from peers.
        </p>

        <div className="mt-8">
          <ReviewsBoard />
        </div>
      </main>
      <SiteFooter />
    </div>
  );
}
