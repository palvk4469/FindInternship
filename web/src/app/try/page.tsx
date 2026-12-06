import type { Metadata } from "next";

import { TryIt } from "@/components/features/try-it";
import { SiteFooter, SiteHeader } from "@/components/site-chrome";

export const metadata: Metadata = {
  title: "See which internships fit you",
  description:
    "Drop your resume or LinkedIn PDF and see the open internships that fit, with the reasons and what's missing. No signup.",
};

export default function TryPage() {
  return (
    <div className="flex flex-1 flex-col bg-fill">
      <SiteHeader />
      <main className="mx-auto w-full max-w-4xl flex-1 px-5 py-12">
        <p className="mb-2 text-[15px] font-semibold text-tint">
          Instant preview
        </p>
        <h1 className="text-3xl font-bold tracking-tight text-zinc-900 sm:text-4xl dark:text-white">
          See which internships fit you
        </h1>
        <p className="mt-3 max-w-2xl leading-relaxed text-zinc-600 dark:text-zinc-400">
          Drop your resume or your LinkedIn profile as a PDF. FindIntern reads your skills, projects, and batch, checks
          every open listing, and shows the ones that fit—with why, what&apos;s missing, and eligibility. Takes a few seconds.
        </p>
        <div className="mt-8 rounded-3xl border glass-thick p-6 sm:p-8">
          <TryIt />
        </div>
      </main>
      <SiteFooter />
    </div>
  );
}
