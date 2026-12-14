import type { Metadata } from "next";
import Link from "next/link";
import { FileUp, Puzzle, ShieldCheck, Trophy } from "lucide-react";

import { ExtensionInstallSteps } from "@/components/features/extension-install";
import { SiteFooter, SiteHeader } from "@/components/site-chrome";

export const metadata: Metadata = {
  title: "FindIntern browser extension",
  description:
    "Free. Fill any job application form in one click with your details, answers and resume, then press Submit yourself.",
};

const FEATURES = [
  {
    icon: FileUp,
    title: "One-click form filling",
    body: "On any application form, even for a job you found yourself, one click fills your name, contact details, links, education and saved answers, and attaches your resume. For jobs you applied to from FindIntern it uses the prepared answers and tailored resume.",
  },
  {
    icon: ShieldCheck,
    title: "You stay in control",
    body: "It never presses Submit. Filled fields are outlined green, questions only you can answer orange. That's also why it works on forms with CAPTCHAs.",
  },
  {
    icon: Trophy,
    title: "LeetCode stats on Practice",
    body: "On leetcode.com, one click saves your solved counts, topics and contest rating to your Practice page, using your own sign-in.",
  },
];

export default function ExtensionPage() {
  return (
    <div className="flex flex-1 flex-col bg-fill">
      <SiteHeader />
      <main className="mx-auto w-full max-w-4xl flex-1 px-5 py-12">
        <p className="mb-2 flex items-center gap-1.5 text-[15px] font-semibold text-tint">
          <Puzzle className="size-4" /> Free browser extension
        </p>
        <h1 className="text-3xl font-bold tracking-tight text-zinc-900 sm:text-4xl dark:text-white">
          Apply on company sites in one click.
        </h1>
        <p className="mt-3 max-w-2xl leading-relaxed text-zinc-600 dark:text-zinc-400">
          Most internships are applied for on the company&apos;s own form. The FindIntern extension fills it for you, so an
          application takes seconds instead of fifteen minutes. Works in Chrome, Edge and Brave.
        </p>

        <div className="mt-8 grid gap-4 sm:grid-cols-3">
          {FEATURES.map(({ icon: Icon, title, body }) => (
            <section key={title} className="rounded-2xl border border-separator glass p-4">
              <Icon className="mb-2 size-5 text-tint" />
              <h2 className="font-semibold text-label">{title}</h2>
              <p className="mt-1 text-[13.5px] leading-relaxed text-label-2">{body}</p>
            </section>
          ))}
        </div>

        <section className="mt-10 rounded-2xl border border-separator glass p-5">
          <h2 className="mb-4 text-xl font-semibold text-label">Install in 2 minutes</h2>
          <ExtensionInstallSteps
            connectStep={
              <>
                <Link href="/settings#extension" className="font-semibold text-tint hover:underline">
                  Sign in to FindIntern
                </Link>
                , open <strong className="text-label">Settings → Extension</strong> and press{" "}
                <strong className="text-label">Connect the extension</strong>. No copying needed.
              </>
            }
          />
        </section>
      </main>
      <SiteFooter />
    </div>
  );
}
