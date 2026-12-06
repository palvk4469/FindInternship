import type { Metadata } from "next";

import { PublicJobs } from "@/components/features/public-jobs";
import { SiteFooter, SiteLogo } from "@/components/site-chrome";

export const metadata: Metadata = {
  title: "Open internships",
  description:
    "Internships from Internshala, Careerlift and company career boards in one list, with duplicates merged and risky listings flagged.",
};

export default function InternshipsPage() {
  return (
    <div className="flex flex-1 flex-col bg-white dark:bg-zinc-950">
      <header className="mx-auto w-full max-w-4xl px-5 py-5"><SiteLogo /></header>
      <main className="mx-auto w-full max-w-4xl flex-1 px-5 py-8">
        <h1 className="text-3xl font-semibold tracking-tight text-zinc-900 dark:text-white">Open internships</h1>
        <p className="mt-3 leading-relaxed text-zinc-600 dark:text-zinc-400">
          Every opening FindIntern has found on job sites and company career pages, newest first, with the same
          job on several sites shown once. Sign up to see which ones fit you, follow companies, and get an alert
          the moment a new one appears.
        </p>
        <div className="mt-8"><PublicJobs /></div>
      </main>
      <SiteFooter />
    </div>
  );
}
