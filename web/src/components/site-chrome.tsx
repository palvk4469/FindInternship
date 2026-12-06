import Link from "next/link";

import { OperatorNote } from "@/components/operator-note";
import { REPO_URL } from "@/lib/site";

export function SiteLogo() {
  return (
    <Link href="/" className="flex items-center gap-2 font-semibold tracking-tight text-zinc-900 dark:text-white">
      <span className="flex size-7 items-center justify-center rounded-lg bg-zinc-900 text-xs font-bold text-white dark:bg-white dark:text-zinc-950">FI</span>
      FindIntern
    </Link>
  );
}

export function SiteFooter() {
  return (
    <footer className="border-t border-zinc-100 dark:border-zinc-900">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-2 px-5 py-8 text-sm text-zinc-500 dark:text-zinc-400">
        <OperatorNote className="w-full" />
        <span>FindIntern · MIT license</span>
        <Link href="/internships" className="hover:text-zinc-900 dark:hover:text-white">Open internships</Link>
        <Link href="/programs" className="hover:text-zinc-900 dark:hover:text-white">Paid programs</Link>
        <Link href="/tools/match" className="hover:text-zinc-900 dark:hover:text-white">Resume vs a job</Link>
        <Link href="/paths" className="hover:text-zinc-900 dark:hover:text-white">What to learn</Link>
        <Link href="/check" className="hover:text-zinc-900 dark:hover:text-white">Is an offer real?</Link>
        <Link href="/privacy" className="hover:text-zinc-900 dark:hover:text-white">Privacy</Link>
        <Link href="/contacts/optout" className="hover:text-zinc-900 dark:hover:text-white">Remove my email</Link>
        <a href={REPO_URL} className="hover:text-zinc-900 dark:hover:text-white">Source code</a>
        <a href={`${REPO_URL}/blob/main/SECURITY.md`} className="hover:text-zinc-900 dark:hover:text-white">Report a security issue</a>
      </div>
    </footer>
  );
}
