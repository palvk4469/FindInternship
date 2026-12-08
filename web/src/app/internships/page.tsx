import type { Metadata } from "next";

import { PublicJobs } from "@/components/features/public-jobs";
import { SiteFooter, SiteHeader } from "@/components/site-chrome";

export const metadata: Metadata = {
  title: "Open internships and fresher jobs",
  description:
    "Internships and fresher jobs from Internshala and hundreds of company career boards in one list, with duplicates merged and risky listings flagged.",
};

export default function InternshipsPage() {
  return (
    <div className="flex flex-1 flex-col bg-fill">
      <SiteHeader />
      <main className="mx-auto w-full max-w-6xl flex-1 px-5 py-12">
        <p className="mb-2 text-[15px] font-semibold text-tint">
          Live directory
        </p>
        <h1 className="text-3xl font-bold tracking-tight text-zinc-900 sm:text-4xl dark:text-white">
          Open internships and fresher jobs
        </h1>
        <p className="mt-3 max-w-2xl leading-relaxed text-zinc-600 dark:text-zinc-400">
          Every opening FindIntern has found on job sites and company career pages, newest first, with duplicates merged.
          Sign up to see which ones fit you, follow companies, and get instant alerts.
        </p>
        <div className="mt-8">
          <PublicJobs />
        </div>
      </main>
      <SiteFooter />
    </div>
  );
}
