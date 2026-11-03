"use client";

import Link from "next/link";

import { Badge, Card } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import type { Onboarding } from "@/lib/types";

const CHECKLIST: { key: keyof Onboarding; title: string; body: string; href: string; optional?: boolean }[] = [
  { key: "profile", title: "Add your details", body: "Name, phone and links for application forms.", href: "/profile" },
  { key: "resumes", title: "Upload your resumes", body: "All the versions you have; we'll pick the best one per job.", href: "/resumes" },
  { key: "facts_confirmed", title: "Confirm your facts", body: "Review what FindIntern is allowed to say about you.", href: "/profile" },
  { key: "preferences", title: "Set your preferences", body: "Roles, locations, stipend and how cautious to be.", href: "/preferences" },
  { key: "email", title: "Connect your email", body: "So applications come from your own address.", href: "/settings" },
  { key: "llm", title: "Add an AI key", body: "Smarter matching and tailored resumes. Gemini has a free tier.", href: "/settings", optional: true },
];

export default function DashboardPage() {
  const { user } = useAuth();
  if (!user) return null;
  const done = CHECKLIST.filter((c) => user.onboarding[c.key]).length;
  const ready = CHECKLIST.filter((c) => !c.optional).every((c) => user.onboarding[c.key]);

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-semibold">Dashboard</h1>
        <p className="mt-1 text-sm text-zinc-500">
          {ready ? "You're all set." : `Setup: ${done} of ${CHECKLIST.length} done.`}{" "}
          <Link href="/matches" className="underline">See your matches →</Link>
        </p>
      </div>
      <Card title="Getting started">
        <div className="mb-5 h-2 overflow-hidden rounded-full bg-zinc-100 dark:bg-zinc-800">
          <div className="h-full rounded-full bg-zinc-900 transition-all dark:bg-white" style={{ width: `${(done / CHECKLIST.length) * 100}%` }} />
        </div>
        <ul className="flex flex-col divide-y divide-zinc-200 dark:divide-zinc-800">
          {CHECKLIST.map((item) => {
            const complete = user.onboarding[item.key];
            return (
              <li key={item.key} className="flex items-center gap-4 py-3">
                <span className={`flex size-6 shrink-0 items-center justify-center rounded-full text-xs ${complete ? "bg-green-600 text-white" : "border border-zinc-300 dark:border-zinc-700"}`}>
                  {complete ? "✓" : ""}
                </span>
                <div className="flex-1">
                  <div className="flex items-center gap-2 font-medium">
                    {item.title}
                    {item.optional && <Badge>Optional</Badge>}
                  </div>
                  <div className="text-sm text-zinc-500">{item.body}</div>
                </div>
                <Link href={item.href} className="text-sm font-medium underline">{complete ? "Edit" : "Start"}</Link>
              </li>
            );
          })}
        </ul>
      </Card>
    </div>
  );
}
