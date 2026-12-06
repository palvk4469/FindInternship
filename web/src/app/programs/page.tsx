import type { Metadata } from "next";

import { ProgramList } from "@/components/features/program-list";
import { SiteFooter, SiteHeader } from "@/components/site-chrome";

export const metadata: Metadata = {
  title: "Programs that pay students to learn",
  description:
    "Open source and research programs that pay students, when their applications usually open, and what each official site says about who can apply and pay.",
};

export default function ProgramsPage() {
  return (
    <div className="flex flex-1 flex-col bg-fill">
      <SiteHeader />
      <main className="mx-auto w-full max-w-4xl flex-1 px-5 py-12">
        <p className="mb-2 text-[15px] font-semibold text-tint">
          Fellowships &amp; Research
        </p>
        <h1 className="text-3xl font-bold tracking-tight text-zinc-900 sm:text-4xl dark:text-white">
          Programs that pay students to learn
        </h1>
        <p className="mt-3 max-w-2xl leading-relaxed text-zinc-600 dark:text-zinc-400">
          Open-source and research programs open to students in India, with verified stipends and a 12-month opening
          calendar. Sign in to set reminders before applications open.
        </p>
        <div className="mt-8">
          <ProgramList />
        </div>
      </main>
      <SiteFooter />
    </div>
  );
}
