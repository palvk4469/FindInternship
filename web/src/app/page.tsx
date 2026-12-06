import type { Metadata } from "next";
import Link from "next/link";
import {
  ArrowRight,
  Ban,
  Check,
  Copy,
  FileText,
  Mail,
  MousePointerClick,
  Search,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  Terminal,
  Undo2,
  X,
} from "lucide-react";

import { SiteFooter, SiteLogo } from "@/components/site-chrome";
import { TryIt } from "@/components/features/try-it";
import { ScoreGauge } from "@/components/ui";
import { REPO_URL } from "@/lib/site";

export const metadata: Metadata = {
  title: { absolute: "FindIntern: find internships you can actually get, and apply in a minute or two" },
};

const SOURCES = ["Internshala", "Careerlift", "Greenhouse boards", "Lever boards", "Ashby boards"];

const STEPS = [
  {
    icon: SlidersHorizontal,
    title: "Tell it once",
    body: "Upload the resumes you already have. FindIntern reads them into a list of facts for you to correct and confirm. Add the roles, cities, stipend and graduation year you want.",
  },
  {
    icon: Search,
    title: "It reads the listings",
    body: "Every few hours it checks job sites and company career boards, merges the same opening posted in different places, and flags listings that ask for fees or look like network marketing.",
  },
  {
    icon: Sparkles,
    title: "You get a short list",
    body: "Wrong city, wrong batch, unpaid or senior roles are left out, and it tells you how many and why. The rest are scored, with what fits and what's missing, and each says how much work applying is: by email, no account needed, or an account on the company's site.",
  },
  {
    icon: MousePointerClick,
    title: "Apply in a minute or two",
    body: "Press Apply and your resume and answers are ready for that job. You check them, then send or submit. It remembers what you applied to, so you never apply twice.",
  },
];

const CHANNELS = [
  {
    icon: Mail,
    title: "Jobs that take email",
    body: "The application goes from your own Gmail or Outlook, with the tailored PDF attached, so replies come straight to you.",
    you: "Read it, press Send",
  },
  {
    icon: FileText,
    title: "Greenhouse, Lever and Ashby forms",
    body: "FindIntern reads the form and prepares every answer. The browser extension fills it in and attaches your resume.",
    you: "Check it, press Submit on the site",
  },
  {
    icon: Copy,
    title: "Everywhere else",
    body: "You get the link, your resume and a cover letter ready to paste. Internshala uses your own account there, and some company sites ask you to create one first. The job card says which, and FindIntern can't make or verify an account for you.",
    you: "Make the account if needed, apply, mark it done",
  },
];

const NEVER = [
  "Add a skill, number or job you didn't confirm",
  "Solve a CAPTCHA or try to look like a human",
  "Log in to Internshala, Naukri or LinkedIn for you",
  "Answer consent, visa or referral questions for you",
  "Send anything unless you approve it, or turn on auto mode yourself",
  "Apply to the same opening twice, on any site",
];

const FAQ = [
  {
    q: "Is it free?",
    a: "Yes. FindIntern is open source under the MIT license. It works without AI, and if you want AI scoring and rewording you bring your own key. Gemini has a free tier.",
  },
  {
    q: "Will it apply to jobs without asking me?",
    a: "Not by default. In review mode, nothing goes out until you press Send. Auto mode is something you switch on: it only acts on strong AI-scored matches, stays within your daily limit, and still leaves anything addressed to a personal email for you to check.",
  },
  {
    q: "Could it put something false on my resume?",
    a: "Names, titles, dates and grades come straight from your confirmed facts. If the AI adds a number, tool or skill, FindIntern undoes it and shows you what it changed. It can't check every phrase, so read your cover letter before you send it.",
  },
  {
    q: "Is my email password safe?",
    a: "Use a Gmail App Password rather than your real password; you can cancel it any time. It's encrypted when stored and never shown again.",
  },
  {
    q: "Why do I have to submit some forms myself?",
    a: "Most company forms have bot protection, and getting around it isn't something FindIntern will do. The extension does the typing and you press Submit, so it stays one click.",
  },
  {
    q: "Do I need an account on every company's site?",
    a: "Sometimes. Many company sites ask you to create an account and verify your email before the form. That part is yours: FindIntern won't create accounts or get past verification for you. Every job shows an estimate up front (apply by email, no account needed, uses your Internshala account, or may need an account on the company site), so start with the easy ones.",
  },
  {
    q: "Do I have to install anything?",
    a: "Not if someone hosts a copy for you: create an account and start. If you'd rather keep everything on a machine you control, the same software runs on your own computer with Docker.",
  },
  {
    q: "Who can see my data?",
    a: "Whoever runs the FindIntern you sign up on. That can be you: it runs on your own computer with Docker. Recruiters only see what you send them, and your AI provider only sees what's needed to score or tailor. You can export or delete everything.",
  },
];

function ProductPreview() {
  return (
    <div className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-xl shadow-zinc-900/5 dark:border-zinc-800 dark:bg-zinc-900">
      <p className="mb-4 text-xs font-medium text-zinc-500 dark:text-zinc-400">Example match</p>
      <div className="flex gap-4">
        <ScoreGauge score={88} size={54} />
        <div className="min-w-0 flex-1">
          <p className="font-semibold text-zinc-900 dark:text-white">Backend Developer Intern</p>
          <p className="text-sm text-zinc-500 dark:text-zinc-400">Acme Labs · Bengaluru · ₹25,000/month</p>
        </div>
      </div>
      <p className="mt-4 text-sm leading-relaxed text-zinc-700 dark:text-zinc-300">
        You&apos;ve built what this role asks for, but they also want Docker.
      </p>
      <ul className="mt-3 flex flex-col gap-1.5 text-sm">
        <li className="flex gap-2 text-emerald-700 dark:text-emerald-400"><Check className="mt-0.5 size-4 shrink-0" />Built REST APIs with FastAPI</li>
        <li className="flex gap-2 text-emerald-700 dark:text-emerald-400"><Check className="mt-0.5 size-4 shrink-0" />Open to the 2026 batch</li>
        <li className="flex gap-2 text-zinc-500 dark:text-zinc-400"><span className="w-4 shrink-0 text-center">–</span>No Docker experience yet</li>
      </ul>
      <div className="mt-5 flex items-center gap-2 border-t border-zinc-100 pt-4 dark:border-zinc-800">
        <span className="rounded-lg bg-zinc-900 px-3 py-1.5 text-xs font-medium text-white dark:bg-white dark:text-zinc-900">Apply</span>
        <span className="rounded-lg border border-zinc-200 px-3 py-1.5 text-xs font-medium text-zinc-700 dark:border-zinc-700 dark:text-zinc-300">Tailor resume</span>
        <span className="ml-auto text-xs text-zinc-500 dark:text-zinc-400">Nothing sent yet</span>
      </div>
    </div>
  );
}

function GuardDemo() {
  return (
    <div className="flex flex-col gap-3 rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900">
      <div>
        <p className="text-xs font-medium text-zinc-500 dark:text-zinc-400">What you confirmed</p>
        <p className="mt-1 text-sm text-zinc-800 dark:text-zinc-200">Wrote unit tests that cut production bugs</p>
      </div>
      <div className="rounded-xl bg-red-500/5 p-3">
        <p className="flex items-center gap-1.5 text-xs font-medium text-red-700 dark:text-red-400"><X className="size-3.5" />AI draft: added a number you never gave</p>
        <p className="mt-1 text-sm text-zinc-500 line-through dark:text-zinc-400">Wrote unit tests that cut production bugs by 40%</p>
      </div>
      <div className="rounded-xl bg-emerald-500/5 p-3">
        <p className="flex items-center gap-1.5 text-xs font-medium text-emerald-700 dark:text-emerald-400"><Undo2 className="size-3.5" />On your resume: your wording, and a note saying why</p>
        <p className="mt-1 text-sm text-zinc-800 dark:text-zinc-200">Wrote unit tests that cut production bugs</p>
      </div>
    </div>
  );
}

function SectionHeading({ title, body }: { title: string; body?: string }) {
  return (
    <div className="max-w-2xl">
      <h2 className="text-3xl font-semibold tracking-tight text-zinc-900 sm:text-4xl dark:text-white">{title}</h2>
      {body && <p className="mt-3 text-lg leading-relaxed text-zinc-600 dark:text-zinc-400">{body}</p>}
    </div>
  );
}

export default function Home() {
  return (
    <div className="flex flex-1 flex-col bg-white dark:bg-zinc-950">
      <header className="sticky top-0 z-40 border-b border-zinc-100 bg-white/90 backdrop-blur-sm dark:border-zinc-900 dark:bg-zinc-950/90">
        <nav aria-label="Main" className="mx-auto flex max-w-6xl items-center gap-6 px-5 py-3.5">
          <SiteLogo />
          <div className="ml-4 hidden items-center gap-6 text-sm text-zinc-600 md:flex dark:text-zinc-400">
            <a href="#how" className="hover:text-zinc-900 dark:hover:text-white">How it works</a>
            <a href="#applying" className="hover:text-zinc-900 dark:hover:text-white">Applying</a>
            <a href="#honest" className="hover:text-zinc-900 dark:hover:text-white">Staying honest</a>
            <a href="#faq" className="hover:text-zinc-900 dark:hover:text-white">FAQ</a>
            <Link href="/internships" className="hover:text-zinc-900 dark:hover:text-white">Internships</Link>
            <Link href="/programs" className="hover:text-zinc-900 dark:hover:text-white">Paid programs</Link>
            <Link href="/paths" className="hover:text-zinc-900 dark:hover:text-white">What to learn</Link>
            <Link href="/check" className="hover:text-zinc-900 dark:hover:text-white">Is an offer real?</Link>
          </div>
          <div className="ml-auto flex items-center gap-2 text-sm">
            <Link href="/login" className="rounded-lg px-3 py-2 font-medium text-zinc-700 hover:bg-zinc-100 dark:text-zinc-300 dark:hover:bg-zinc-900">Log in</Link>
            <Link href="/signup" className="rounded-lg bg-zinc-900 px-3.5 py-2 font-medium text-white hover:bg-zinc-800 dark:bg-white dark:text-zinc-900 dark:hover:bg-zinc-200">Get started</Link>
          </div>
        </nav>
      </header>

      <main>
        <section className="mx-auto grid max-w-6xl items-center gap-12 px-5 pt-16 pb-14 lg:grid-cols-[1.15fr_1fr] lg:pt-24 lg:pb-20">
          <div>
            <h1 className="text-4xl leading-[1.08] font-semibold tracking-tight text-zinc-900 sm:text-6xl dark:text-white">
              Stop rewriting the same internship application.
            </h1>
            <p className="mt-6 max-w-xl text-lg leading-relaxed text-zinc-600 dark:text-zinc-400">
              FindIntern checks the job sites for you, shows you the internships that actually fit, and tells you up front
              how much work each one is to apply for. It gets your resume and answers ready, so applying takes a minute
              or two. You decide what gets sent.
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-3">
              <a href="#try" className="inline-flex items-center gap-2 rounded-xl bg-zinc-900 px-5 py-3 font-medium text-white hover:bg-zinc-800 dark:bg-white dark:text-zinc-900 dark:hover:bg-zinc-200">
                Drop your resume or LinkedIn PDF <ArrowRight className="size-4" />
              </a>
              <Link href="/internships" className="rounded-xl border border-zinc-200 px-5 py-3 font-medium text-zinc-800 hover:bg-zinc-50 dark:border-zinc-800 dark:text-zinc-200 dark:hover:bg-zinc-900">
                Browse internships
              </Link>
            </div>
            <p className="mt-5 text-sm text-zinc-500 dark:text-zinc-400">Free and open source. Works with your LinkedIn PDF. No signup to try.</p>
          </div>
          <ProductPreview />
        </section>

        <section aria-label="Where FindIntern looks" className="border-y border-zinc-100 bg-zinc-50/60 dark:border-zinc-900 dark:bg-zinc-900/30">
          <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-2 px-5 py-5 text-sm">
            <span className="font-medium text-zinc-900 dark:text-white">Looks across</span>
            {SOURCES.map((s) => <span key={s} className="text-zinc-600 dark:text-zinc-400">{s}</span>)}
          </div>
        </section>

        <section id="try" className="mx-auto max-w-4xl scroll-mt-20 px-5 pt-16 pb-6">
          <SectionHeading
            title="See which internships fit you right now"
            body="Drop your resume or LinkedIn “Save to PDF” export (or paste your profile text). No signup, no AI, and nothing stored on our servers."
          />
          <div className="mt-8 rounded-2xl border border-zinc-200/80 bg-white p-6 shadow-xs dark:border-zinc-800 dark:bg-zinc-900/50">
            <TryIt />
          </div>
        </section>

        <section id="how" className="mx-auto max-w-6xl scroll-mt-20 px-5 py-20">
          <SectionHeading title="From a pile of listings to a short list" body="About five minutes of setup. After that, you only look at what's worth your time." />
          <ol className="mt-12 grid gap-x-10 gap-y-10 md:grid-cols-2">
            {STEPS.map((step, i) => (
              <li key={step.title} className="flex gap-4">
                <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-zinc-100 text-zinc-700 dark:bg-zinc-900 dark:text-zinc-300">
                  <step.icon className="size-5" />
                </span>
                <div>
                  <h3 className="text-lg font-semibold text-zinc-900 dark:text-white">{i + 1}. {step.title}</h3>
                  <p className="mt-1.5 leading-relaxed text-zinc-600 dark:text-zinc-400">{step.body}</p>
                </div>
              </li>
            ))}
          </ol>
        </section>

        <section id="applying" className="scroll-mt-20 bg-zinc-50/60 py-20 dark:bg-zinc-900/30">
          <div className="mx-auto max-w-6xl px-5">
            <SectionHeading title="Every application goes the way that job allows" body="Some jobs can be emailed. Most company forms have to be submitted by you, and many want an account on the company's site first. FindIntern tells you which before you start, and does the rest of the work." />
            <div className="mt-12 grid gap-4 md:grid-cols-3">
              {CHANNELS.map((c) => (
                <div key={c.title} className="flex flex-col rounded-2xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-900">
                  <c.icon className="size-5 text-zinc-500 dark:text-zinc-400" />
                  <h3 className="mt-4 font-semibold text-zinc-900 dark:text-white">{c.title}</h3>
                  <p className="mt-2 flex-1 text-sm leading-relaxed text-zinc-600 dark:text-zinc-400">{c.body}</p>
                  <p className="mt-5 border-t border-zinc-100 pt-3 text-sm dark:border-zinc-800">
                    <span className="text-zinc-500 dark:text-zinc-400">You: </span>
                    <span className="font-medium text-zinc-900 dark:text-white">{c.you}</span>
                  </p>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section id="honest" className="mx-auto grid max-w-6xl scroll-mt-20 items-start gap-12 px-5 py-20 lg:grid-cols-2">
          <div>
            <SectionHeading title="Your resume stays true" body="Tailoring means choosing and rewording what you've really done. If the AI adds something you never confirmed, it gets undone, and you see exactly what changed." />
            <div className="mt-8"><GuardDemo /></div>
          </div>
          <div>
            <h3 className="flex items-center gap-2 text-xl font-semibold text-zinc-900 dark:text-white">
              <ShieldCheck className="size-5 text-emerald-600 dark:text-emerald-400" /> What FindIntern won&apos;t do
            </h3>
            <ul className="mt-6 flex flex-col divide-y divide-zinc-100 dark:divide-zinc-900">
              {NEVER.map((item) => (
                <li key={item} className="flex gap-3 py-3.5 text-zinc-700 dark:text-zinc-300">
                  <Ban className="mt-0.5 size-4 shrink-0 text-zinc-400 dark:text-zinc-500" />
                  {item}
                </li>
              ))}
            </ul>
            <p className="mt-6 text-sm leading-relaxed text-zinc-500 dark:text-zinc-400">
              It uses public job APIs and pages that sites allow bots to read, identifies itself honestly, and spaces out
              what it sends. <a href={`${REPO_URL}/blob/main/docs/ethics.md`} className="underline hover:text-zinc-900 dark:hover:text-white">Read the details.</a>
            </p>
          </div>
        </section>

        <section className="bg-zinc-950 py-20 text-white">
          <div className="mx-auto grid max-w-6xl items-center gap-10 px-5 lg:grid-cols-2">
            <div>
              <h2 className="text-3xl font-semibold tracking-tight sm:text-4xl">Run it yourself, or run it for your college</h2>
              <p className="mt-3 text-lg leading-relaxed text-zinc-400">
                You don&apos;t have to install anything to use a hosted copy. If you&apos;d rather control your data, the same
                software runs on your own machine, and a coding club can host one copy for its college.
              </p>
              <a href={`${REPO_URL}/blob/main/docs/self-hosting.md`} className="mt-6 inline-flex items-center gap-1.5 font-medium underline-offset-4 hover:underline">
                Self-hosting guide <ArrowRight className="size-4" />
              </a>
            </div>
            <div className="rounded-2xl border border-zinc-800 bg-zinc-900 p-5 font-mono text-sm leading-7 text-zinc-300">
              <p className="mb-2 flex items-center gap-2 font-sans text-xs text-zinc-500"><Terminal className="size-3.5" />Needs Docker</p>
              <p>git clone {REPO_URL.replace("https://", "")}.git</p>
              <p>cd FindInternship</p>
              <p>./scripts/init-env.sh</p>
              <p className="text-white">docker compose up --build</p>
            </div>
          </div>
        </section>

        <section id="faq" className="mx-auto max-w-3xl scroll-mt-20 px-5 py-20">
          <h2 className="text-3xl font-semibold tracking-tight text-zinc-900 sm:text-4xl dark:text-white">Questions</h2>
          <div className="mt-8 divide-y divide-zinc-200 border-y border-zinc-200 dark:divide-zinc-800 dark:border-zinc-800">
            {FAQ.map((item) => (
              <details key={item.q} className="group py-4">
                <summary className="cursor-pointer list-none font-medium text-zinc-900 marker:hidden dark:text-white">
                  <span className="flex items-center justify-between gap-4">
                    {item.q}
                    <span aria-hidden className="text-xl leading-none text-zinc-400 transition-transform group-open:rotate-45">+</span>
                  </span>
                </summary>
                <p className="mt-2 leading-relaxed text-zinc-600 dark:text-zinc-400">{item.a}</p>
              </details>
            ))}
          </div>
        </section>

        <section className="border-t border-zinc-100 dark:border-zinc-900">
          <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-6 px-5 py-16">
            <div>
              <h2 className="text-2xl font-semibold tracking-tight text-zinc-900 dark:text-white">Set it up once, then just check your short list.</h2>
              <p className="mt-1 text-zinc-600 dark:text-zinc-400">Have a resume PDF handy. It takes about five minutes.</p>
            </div>
            <Link href="/signup" className="inline-flex items-center gap-2 rounded-xl bg-zinc-900 px-5 py-3 font-medium text-white hover:bg-zinc-800 dark:bg-white dark:text-zinc-900 dark:hover:bg-zinc-200">
              Get started <ArrowRight className="size-4" />
            </Link>
          </div>
        </section>
      </main>

      <SiteFooter />
    </div>
  );
}
