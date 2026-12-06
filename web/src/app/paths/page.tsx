import type { Metadata } from "next";

import { CareerPaths } from "@/components/features/career-paths";
import { SiteFooter, SiteHeader } from "@/components/site-chrome";

export const metadata: Metadata = {
  title: "What to learn next",
  description:
    "Step-by-step paths to a developer internship, with free resources and how often each skill appears in real internship listings.",
};

export default function PathsPage() {
  return (
    <div className="flex flex-1 flex-col bg-fill">
      <SiteHeader />
      <main className="mx-auto w-full max-w-4xl flex-1 px-5 py-12">
        <p className="mb-2 text-[15px] font-semibold text-tint">
          Roadmaps
        </p>
        <h1 className="text-3xl font-bold tracking-tight text-zinc-900 sm:text-4xl dark:text-white">
          What to learn next
        </h1>
        <p className="mt-3 max-w-2xl leading-relaxed text-zinc-600 dark:text-zinc-400">
          Not ready to apply yet? Pick a path with free resources, concrete project ideas, and live demand data from real
          internship listings.
        </p>
        <div className="mt-8">
          <CareerPaths />
        </div>
      </main>
      <SiteFooter />
    </div>
  );
}
