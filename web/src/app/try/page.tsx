import type { Metadata } from "next";

import { TryIt } from "@/components/features/try-it";
import { SiteFooter, SiteLogo } from "@/components/site-chrome";

export const metadata: Metadata = {
  title: "See which internships fit you",
  description:
    "Drop your resume or LinkedIn PDF and see the open internships that fit, with the reasons and what's missing. No signup.",
};

export default function TryPage() {
  return (
    <div className="flex flex-1 flex-col bg-white dark:bg-zinc-950">
      <header className="mx-auto w-full max-w-4xl px-5 py-5"><SiteLogo /></header>
      <main className="mx-auto w-full max-w-4xl flex-1 px-5 py-8">
        <h1 className="text-3xl font-semibold tracking-tight text-zinc-900 dark:text-white">See which internships fit you</h1>
        <p className="mt-3 leading-relaxed text-zinc-600 dark:text-zinc-400">
          Drop your resume or your LinkedIn profile as a PDF. FindIntern reads your skills, projects and batch, checks
          every open listing, and shows the ones that fit, with why, what&apos;s missing, and whether you meet the
          criteria. It takes a few seconds.
        </p>
        <div className="mt-8"><TryIt /></div>
      </main>
      <SiteFooter />
    </div>
  );
}
