import type { Metadata } from "next";

import { ProgramList } from "@/components/features/program-list";
import { SiteFooter, SiteLogo } from "@/components/site-chrome";

export const metadata: Metadata = {
  title: "Programs that pay students to learn",
  description:
    "Open source and research programs that pay students, when their applications usually open, and what each official site says about who can apply and pay.",
};

export default function ProgramsPage() {
  return (
    <div className="flex flex-1 flex-col bg-white dark:bg-zinc-950">
      <header className="mx-auto w-full max-w-3xl px-5 py-5"><SiteLogo /></header>
      <main className="mx-auto w-full max-w-3xl flex-1 px-5 py-8">
        <h1 className="text-3xl font-semibold tracking-tight text-zinc-900 dark:text-white">
          Programs that pay students to learn
        </h1>
        <p className="mt-3 leading-relaxed text-zinc-600 dark:text-zinc-400">
          Some programs pay you a stipend to work on open source or research projects, and they are open to students
          in India. Each card says only what the program&apos;s own site states, and when we checked. Sign in to get a
          reminder a week before applications usually open.
        </p>
        <div className="mt-8"><ProgramList /></div>
      </main>
      <SiteFooter />
    </div>
  );
}
