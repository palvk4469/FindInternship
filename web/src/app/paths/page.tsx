import type { Metadata } from "next";

import { CareerPaths } from "@/components/features/career-paths";
import { SiteFooter, SiteLogo } from "@/components/site-chrome";

export const metadata: Metadata = {
  title: "What to learn next",
  description:
    "Step-by-step paths to a developer internship, with free resources and how often each skill appears in real internship listings.",
};

export default function PathsPage() {
  return (
    <div className="flex flex-1 flex-col bg-white dark:bg-zinc-950">
      <header className="mx-auto w-full max-w-3xl px-5 py-5"><SiteLogo /></header>
      <main className="mx-auto w-full max-w-3xl flex-1 px-5 py-8">
        <h1 className="text-3xl font-semibold tracking-tight text-zinc-900 dark:text-white">What to learn next</h1>
        <p className="mt-3 leading-relaxed text-zinc-600 dark:text-zinc-400">
          Not ready to apply yet? Pick a path. Every step has free resources and a small project to put on your
          resume, and shows how often its skills appear in the internships we track right now.
        </p>
        <div className="mt-8"><CareerPaths /></div>
      </main>
      <SiteFooter />
    </div>
  );
}
