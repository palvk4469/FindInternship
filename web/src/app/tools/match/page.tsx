import type { Metadata } from "next";

import { MatchTool } from "@/components/features/match-tool";
import { SiteFooter, SiteLogo } from "@/components/site-chrome";

export const metadata: Metadata = {
  title: "Does my resume match this job?",
  description:
    "Paste a job description and your resume to see which of its technologies your resume shows. Free, no login, nothing stored.",
};

export default function MatchToolPage() {
  return (
    <div className="flex flex-1 flex-col bg-white dark:bg-zinc-950">
      <header className="mx-auto w-full max-w-3xl px-5 py-5"><SiteLogo /></header>
      <main className="mx-auto w-full max-w-3xl flex-1 px-5 py-8">
        <h1 className="text-3xl font-semibold tracking-tight text-zinc-900 dark:text-white">
          Does my resume match this job?
        </h1>
        <p className="mt-3 leading-relaxed text-zinc-600 dark:text-zinc-400">
          Paste a job description and your resume. You&apos;ll see which of the job&apos;s technologies your resume
          shows and which it doesn&apos;t. Free, no login, and nothing you paste is kept.
        </p>
        <div className="mt-8"><MatchTool /></div>
      </main>
      <SiteFooter />
    </div>
  );
}
