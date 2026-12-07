"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Building2, Bug, Check, Code2, Gift, Lock, MessageSquareHeart, Share2, Star } from "lucide-react";

import { cx } from "@/components/ui";
import { api } from "@/lib/api";
import { REPO_URL } from "@/lib/site";
import type { User } from "@/lib/types";

const PROMISES = [
  {
    icon: Gift,
    title: "Every feature is free",
    body: "Matching, tailored resumes, outreach and alerts. No premium plan and no trial that runs out.",
  },
  {
    icon: Lock,
    title: "No one pays to go first",
    body: "There is no paid tier, so nobody sees listings earlier or gets jobs the rest of you can't see.",
  },
  {
    icon: Code2,
    title: "Open source",
    body: "The code is on GitHub. Anyone can read how matching works, or run their own copy.",
  },
];

type Action = {
  key: string;
  icon: typeof Star;
  tile: string;
  title: string;
  body: string;
  cta: string;
  href?: string;
  external?: boolean;
  onClick?: () => void;
};

/** How to help FindIntern without paying anything. */
export function SupportBoard() {
  const [viewer, setViewer] = useState<User | null>(null);
  const [shared, setShared] = useState(false);

  useEffect(() => {
    api<User>("/auth/me").then(setViewer).catch(() => undefined);
  }, []);

  async function share() {
    const url = window.location.origin;
    const text = `FindIntern finds internships that fit you and helps you apply. Free for every student: ${url}`;
    if (navigator.share) {
      try {
        await navigator.share({ title: "FindIntern", text, url });
        return;
      } catch {
        // Cancelled, or sharing isn't available: copy instead.
      }
    }
    try {
      await navigator.clipboard.writeText(text);
      setShared(true);
      window.setTimeout(() => setShared(false), 2500);
    } catch {
      // Clipboard blocked: nothing else to do.
    }
  }

  const actions: Action[] = [
    {
      key: "star",
      icon: Star,
      tile: "bg-amber-500/15 text-amber-500",
      title: "Star the project on GitHub",
      body: "Stars help other students and contributors trust the project.",
      cta: "Star on GitHub",
      href: REPO_URL,
      external: true,
    },
    {
      key: "review",
      icon: MessageSquareHeart,
      tile: "bg-rose-500/15 text-rose-500",
      title: "Write an honest review",
      body: "Say what helped and what didn't, so the next student knows what to expect.",
      cta: "Write a review",
      href: "/reviews",
    },
    {
      key: "share",
      icon: Share2,
      tile: "bg-sky-500/15 text-sky-500",
      title: "Share it with your batch",
      body: "Send it to friends getting ready for internships or placements.",
      cta: shared ? "Link copied" : "Share link",
      onClick: () => void share(),
    },
    {
      key: "board",
      icon: Building2,
      tile: "bg-emerald-500/15 text-emerald-500",
      title: "Suggest a company",
      body: "Know a company with a careers page we don't check yet? Tell us, and everyone gets its jobs.",
      cta: viewer ? "Suggest a company" : "Sign up to suggest",
      href: viewer ? "/sources" : "/signup",
    },
    {
      key: "code",
      icon: Bug,
      tile: "bg-violet-500/15 text-violet-500",
      title: "Report a bug or send code",
      body: "Open an issue for anything broken, or send a pull request.",
      cta: "Open GitHub issues",
      href: `${REPO_URL}/issues`,
      external: true,
    },
  ];

  return (
    <div className="flex flex-col gap-10">
      <section className="glass grid gap-6 rounded-3xl border p-6 sm:p-8 md:grid-cols-3">
        {PROMISES.map(({ icon: Icon, title, body }) => (
          <div key={title} className="flex flex-col gap-2">
            <span className="flex size-10 items-center justify-center rounded-xl bg-tint/12 text-tint">
              <Icon className="size-5" />
            </span>
            <h2 className="text-[17px] font-semibold text-label">{title}</h2>
            <p className="text-sm leading-relaxed text-label-2">{body}</p>
          </div>
        ))}
      </section>

      <section>
        <h2 className="text-xl font-semibold tracking-tight text-label">Ways to help that cost nothing</h2>
        <p className="mt-1 text-sm text-label-2">Each one helps another student find FindIntern, or makes the job lists better.</p>
        <ul className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {actions.map(({ key, icon: Icon, tile, title, body, cta, href, external, onClick }) => {
            const button = cx(
              "pressable mt-auto inline-flex h-9 w-fit items-center gap-1.5 rounded-full border px-4 text-[13px] font-medium",
              "glass text-label hover:brightness-[1.03]",
            );
            return (
              <li key={key} className="glass glass-interactive flex flex-col gap-3 rounded-2xl border p-5">
                <span className={cx("flex size-10 items-center justify-center rounded-xl", tile)}>
                  <Icon className="size-5" />
                </span>
                <div>
                  <h3 className="font-semibold text-label">{title}</h3>
                  <p className="mt-1 text-sm leading-relaxed text-label-2">{body}</p>
                </div>
                {href ? (
                  external ? (
                    <a href={href} target="_blank" rel="noreferrer" className={button}>
                      {cta}
                    </a>
                  ) : (
                    <Link href={href} className={button}>
                      {cta}
                    </Link>
                  )
                ) : (
                  <button type="button" onClick={onClick} className={button}>
                    {shared && key === "share" && <Check className="size-3.5 text-emerald-500" />}
                    {cta}
                  </button>
                )}
              </li>
            );
          })}
        </ul>
      </section>
    </div>
  );
}
