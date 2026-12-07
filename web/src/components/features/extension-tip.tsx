"use client";

import Link from "next/link";
import { Puzzle } from "lucide-react";

import { useAuth } from "@/lib/auth";

/** For a form the student fills on the company's site: the extension does it in one click. */
export function ExtensionTip() {
  const { user } = useAuth();
  if (!user || user.has_extension) return null;
  return (
    <div className="flex items-start gap-3 rounded-2xl border border-tint/25 bg-tint/6 p-3">
      <span className="flex size-8 shrink-0 items-center justify-center rounded-xl bg-tint/15 text-tint">
        <Puzzle className="size-4" />
      </span>
      <p className="text-[13px] leading-relaxed text-label">
        <strong>Fill this form in one click.</strong> The free FindIntern browser extension types these answers and
        attaches your tailored resume on the company&apos;s site. You check it and press Submit.{" "}
        <Link href="/settings#extension" className="font-semibold text-tint hover:underline">
          Add it in 2 minutes
        </Link>
      </p>
    </div>
  );
}
