import type { Metadata } from "next";

import { SiteFooter, SiteLogo } from "@/components/site-chrome";

export const metadata: Metadata = {
  title: "Privacy",
  description: "What FindIntern stores, who can see it, and how to export or delete it.",
};

const SECTIONS: { title: string; items: string[] }[] = [
  {
    title: "What's stored",
    items: [
      "Your email address and a hashed password.",
      "Your profile, the resumes you upload, the facts taken from them, and your preferences.",
      "Your matches, tailored resumes, cover letters, form answers and application history.",
      "Your email settings and AI key, if you add them. These are encrypted, and never shown again.",
      "A log of the emails sent for you, and short-lived verification codes.",
      "Hiring contacts you add yourself. Only you can see them.",
      "If you turn on reply tracking, only whether a company answered an email FindIntern sent (interested, not now, auto-reply or bounce) and when. Your inbox is opened read-only, other mail is never opened, and reply text is never kept.",
      "The public \"Is this offer real?\" checker only reads what you paste, to look for scam patterns. It doesn't open links and doesn't keep your text.",
      "\"See which internships fit you\" (/try) reads the resume or LinkedIn PDF you drop once, with rules only (no AI), and keeps nothing on the server. Your browser keeps what was read for a day, so you can bring it into your account after signing up; \"No thanks\" deletes it.",
    ],
  },
  {
    title: "Who sees it",
    items: [
      "Whoever runs this copy of FindIntern, since it's stored on their server. If you run it yourself, that's only you.",
      "Recruiters and companies see only what you send them.",
      "Your AI provider receives your confirmed facts, resume text and the job listing so it can score and tailor. Their privacy terms apply to that.",
      "If you haven't added your own AI key, this copy may use a key shared by whoever runs it. Your resume then goes to that AI provider under their account, and free plans may use it to improve the provider's products. Add your own key in Settings to avoid this.",
      "Your mail provider handles the emails sent from your address.",
    ],
  },
  {
    title: "What isn't done",
    items: [
      "No analytics, advertising or tracking. The only cookie keeps you logged in.",
      "Your data isn't sold or shared for any other purpose.",
      "Hiring emails shown to students are only ones a company published itself (in a job listing or its own Hacker News hiring post), with a link to where. Addresses are never guessed, probed or taken from LinkedIn. Anyone can remove theirs at /contacts/optout, and it is never shown or emailed again.",
    ],
  },
  {
    title: "How long it's kept",
    items: [
      "Your data stays until you delete your account.",
      "Email logs are removed after 180 days. Closed job listings you didn't apply to are removed after 90 days.",
    ],
  },
  {
    title: "Your control",
    items: [
      "Export everything, or permanently delete your account and files, from Settings at any time.",
      "Revoke browser extension tokens and delete remembered answers in Settings.",
    ],
  },
];

export default function PrivacyPage() {
  return (
    <div className="flex flex-1 flex-col bg-white dark:bg-zinc-950">
      <header className="mx-auto w-full max-w-3xl px-5 py-5"><SiteLogo /></header>
      <main className="mx-auto w-full max-w-3xl flex-1 px-5 py-8">
        <h1 className="text-3xl font-semibold tracking-tight text-zinc-900 dark:text-white">Privacy</h1>
        <p className="mt-3 leading-relaxed text-zinc-600 dark:text-zinc-400">
          This describes what the FindIntern software does. Anyone can run their own copy, so the person or group running
          this one is responsible for your data. Ask them if you have questions.
        </p>
        {SECTIONS.map((s) => (
          <section key={s.title} className="mt-8">
            <h2 className="text-lg font-semibold text-zinc-900 dark:text-white">{s.title}</h2>
            <ul className="mt-2 list-disc space-y-1.5 pl-5 leading-relaxed text-zinc-700 dark:text-zinc-300">
              {s.items.map((item) => <li key={item}>{item}</li>)}
            </ul>
          </section>
        ))}
      </main>
      <SiteFooter />
    </div>
  );
}
