import type { Metadata } from "next";

import { MatchTool } from "@/components/features/match-tool";
import { SiteFooter, SiteHeader } from "@/components/site-chrome";

export const metadata: Metadata = {
  title: "Does my resume match this job?",
  description:
    "Paste a job description and your resume to see which of its technologies your resume shows. Free, no login, nothing stored.",
};

export default function MatchToolPage() {
  return (
    <div className="flex flex-1 flex-col bg-fill">
      <SiteHeader />
      <main className="mx-auto w-full max-w-4xl flex-1 px-5 py-12">
        <p className="mb-2 text-[15px] font-semibold text-tint">
          Free tool
        </p>
        <h1 className="text-3xl font-bold tracking-tight text-zinc-900 sm:text-4xl dark:text-white">
          Does my resume match this job?
        </h1>
        <p className="mt-3 max-w-2xl leading-relaxed text-zinc-600 dark:text-zinc-400">
          Paste a job description and your resume to see which technologies your resume already highlights and where the
          gaps are. Free, no login, nothing kept.
        </p>
        <div className="mt-8 rounded-3xl border glass p-6 sm:p-8">
          <MatchTool />
        </div>
      </main>
      <SiteFooter />
    </div>
  );
}
