import type { Metadata } from "next";
import {
  ArrowRight,
  BarChart3,
  Ban,
  Bell,
  Check,
  Code2,
  Copy,
  FileText,
  Flame,
  GraduationCap,
  Handshake,
  Mail,
  MessageSquareReply,
  MousePointerClick,
  Search,
  ShieldAlert,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  Star,
  Terminal,
} from "lucide-react";

import {
  FinalCtaButton,
  FreshOpenings,
  GuardDemoCard,
  HeroActions,
  HeroPreviewCard,
  LandingReviewsSection,
  LiveStats,
} from "@/components/landing-showcase";
import { TryIt } from "@/components/features/try-it";
import { SiteFooter, SiteHeader } from "@/components/site-chrome";
import { REPO_URL } from "@/lib/site";

export const metadata: Metadata = {
  title: { absolute: "FindIntern: find internships you can actually get, and apply in a minute or two" },
};

const SOURCES = [
  "Internshala",
  "Greenhouse",
  "Lever",
  "Ashby",
  "SmartRecruiters",
  "Recruitee",
  "Workable",
  "Breezy HR",
  "Funding news",
  "HN hiring",
];

const STEPS = [
  {
    icon: SlidersHorizontal,
    title: "Tell it once",
    body: "Upload your resumes or LinkedIn PDF. FindIntern turns them into confirmed facts—skills, projects, batch, and preferences—for you to approve.",
  },
  {
    icon: Search,
    title: "It reads the market",
    body: "Polls ATS career boards, job portals, funding news, and Hacker News hiring posts every few hours—merging duplicates and flagging risky offers.",
  },
  {
    icon: Sparkles,
    title: "Get a scored short list",
    body: "Wrong city, wrong batch, or unpaid listings are filtered out with clear explanations. Matches show fit score, gaps, and upfront apply effort.",
  },
  {
    icon: MousePointerClick,
    title: "Apply or reach out cleanly",
    body: "Send tailored resumes or cold emails from your own mailbox, use the extension for ATS forms, and track every reply into interview prep.",
  },
];

const FEATURES = [
  {
    icon: Sparkles,
    tile: "bg-violet-500",
    title: "Matches that explain themselves",
    body: "Every score says why you fit, what's missing, and whether you're eligible for the batch. Wrong city, unpaid or expired listings never reach you.",
    wide: true,
  },
  {
    icon: Flame,
    tile: "bg-orange-500",
    title: "Startups hiring right now",
    body: "Fresh funding rounds and Hacker News hiring posts, so you write before the job is even posted.",
  },
  {
    icon: Mail,
    tile: "bg-blue-500",
    title: "Cold emails in your voice",
    body: "Drafted from your real projects and the company's news, checked for clichés, sent from your own Gmail.",
  },
  {
    icon: Handshake,
    tile: "bg-sky-500",
    title: "Warm referral asks",
    body: "Paste a hiring or referral post, generate a concise Truth-Guarded ask, and track follow-ups from To ask to Referred.",
  },
  {
    icon: Code2,
    tile: "bg-teal-500",
    title: "Coding prep tracker",
    body: "Sync Codeforces, AtCoder and LeetCode stats into a yearly heatmap, spot weak DSA topics, and turn verified ratings into resume facts.",
  },
  {
    icon: MessageSquareReply,
    tile: "bg-emerald-500",
    title: "Follow-ups and replies",
    body: "Polite follow-ups in the same thread on day 4 and 10. They stop the moment someone answers.",
  },
  {
    icon: GraduationCap,
    tile: "bg-indigo-500",
    title: "Interview prep on a yes",
    body: "A positive reply opens a prep pack: the company's news, the role against your facts, likely questions and your three best stories.",
  },
  {
    icon: Bell,
    tile: "bg-red-500",
    title: "Daily picks on Telegram",
    body: "Three picks a morning, with buttons to draft, save or skip. Approve sends from your phone.",
  },
  {
    icon: BarChart3,
    tile: "bg-pink-500",
    title: "Honest outcomes",
    body: "Your real reply rates by channel and draft quality, so you know what works.",
  },
  {
    icon: ShieldAlert,
    tile: "bg-amber-500",
    title: "Scam and fee checks",
    body: "Listings that ask for money, or offers that look fake, are flagged before you waste a day on them.",
  },
];

const COMPARE_ROWS = [
  {
    aspect: "Where jobs come from",
    others: "Noisy sponsored boards or delayed reposts",
    findintern: "Direct ATS boards, funding news & HN hiring",
  },
  {
    aspect: "Resume & email honesty",
    others: "AI invents metrics or generic buzzwords",
    findintern: "Truth Guard reverts every unconfirmed claim",
  },
  {
    aspect: "Outreach & referrals",
    others: "Bulk blasts from unknown addresses",
    findintern: "1-to-1 cold drafts & referral asks from your Gmail",
  },
  {
    aspect: "Prep to offer",
    others: "Just a job list—prep lives elsewhere",
    findintern: "Company interview prep + CP/DSA tracker built in",
  },
  {
    aspect: "Pricing",
    others: "Upfront paywall before you see real fit",
    findintern: "Free core + daily shared AI (or your own free Gemini key)",
  },
];

const CHANNELS = [
  {
    icon: Mail,
    badge: "Personal SMTP",
    title: "Jobs & startups via email",
    body: "Drafted from your confirmed facts and company news, checked against clichés, and sent straight from your Gmail or Outlook with your tailored PDF.",
    you: "Review draft, press Send",
  },
  {
    icon: FileText,
    badge: "ATS Extension",
    title: "Greenhouse, Lever & Ashby",
    body: "FindIntern inspects the live form and maps answers from your profile and remembered responses. The browser extension fills fields and attaches your PDF.",
    you: "Verify answers, press Submit",
  },
  {
    icon: Copy,
    badge: "Guided Hand-off",
    title: "Portals & company accounts",
    body: "Shows whether a site uses your Internshala login or needs a company account first, preparing your link, tailored PDF, and copy-ready cover letter.",
    you: "Apply on portal, mark done",
  },
];

const NEVER = [
  "Invent a skill, metric, or employer you didn't confirm",
  "Solve CAPTCHAs or evade bot protection",
  "Log in to LinkedIn, Internshala, or Naukri for you",
  "Guess demographic, visa, consent, or referral answers",
  "Send an email without your approval or explicit auto rule",
  "Apply to the same opening twice across any site",
];

const FAQ = [
  {
    q: "Is it free?",
    a: "Yes. FindIntern is open source under the MIT license. All core matching, resume parsing, scam checks, and outreach templates work without AI. Add your own key (Gemini has a free tier) for AI scoring and rewording.",
  },
  {
    q: "Will it apply to jobs without asking me?",
    a: "Never by default. In review mode, nothing is sent until you press Send. Optional auto mode only acts on high-confidence AI matches within your daily limits and still hands off personal recruiter emails for manual review.",
  },
  {
    q: "Could it put something false on my resume or cold email?",
    a: "Names, titles, dates, and grades come strictly from your confirmed facts. Our verification guard automatically reverts added numbers, unconfirmed skills, or unsupported company claims and shows you a line-by-line audit.",
  },
  {
    q: "Is my email password safe?",
    a: "Use a dedicated Gmail or Outlook App Password rather than your primary password. Credentials are encrypted with Fernet at rest, never displayed again, and IMAP reply tracking opens your inbox strictly read-only.",
  },
  {
    q: "Why do I have to submit some forms myself?",
    a: "Most company ATS portals use CAPTCHAs or anti-bot checks, and bypassing them goes against our rules. The extension handles typing and file uploads so you only review and click Submit.",
  },
  {
    q: "Who can see my data?",
    a: "Only the FindIntern instance you sign up on—which can be your own machine via Docker. Recruiters only see what you send, and you can export or permanently delete all data anytime.",
  },
];

function SectionHeading({
  eyebrow,
  title,
  body,
}: {
  eyebrow?: string;
  title: string;
  body?: string;
}) {
  return (
    <div className="max-w-2xl">
      {eyebrow && (
        <p className="mb-2.5 text-[15px] font-semibold text-tint">
          {eyebrow}
        </p>
      )}
      <h2 className="text-3xl font-bold tracking-[-0.025em] text-zinc-900 sm:text-4xl dark:text-white">
        {title}
      </h2>
      {body && <p className="mt-3 text-base leading-relaxed text-zinc-600 sm:text-lg dark:text-zinc-400">{body}</p>}
    </div>
  );
}

export default function Home() {
  return (
    <div className="flex flex-1 flex-col bg-fill">
      <SiteHeader />

      <main className="flex-1">
        {/* Hero */}
        <section className="relative overflow-hidden border-b border-separator">
          <div aria-hidden className="pointer-events-none absolute inset-0 bg-grid" />
          <div aria-hidden className="pointer-events-none absolute inset-0 bg-spotlight" />

          <div className="relative mx-auto grid max-w-6xl items-center gap-12 px-5 pt-16 pb-16 lg:grid-cols-[1.12fr_1fr] lg:pt-24 lg:pb-24">
            <div>
              <div className="mb-6 inline-flex items-center gap-2 rounded-full border glass px-3.5 py-1 text-xs font-medium text-label-2">
                <span className="size-1.5 rounded-full bg-emerald-500" />
                <span>Free and open source · For students everywhere</span>
              </div>

              <h1 className="text-4xl leading-[1.06] font-bold tracking-[-0.03em] text-zinc-900 sm:text-5xl lg:text-[3.5rem] dark:text-white">
                Land startup internships faster—without spam or made-up resumes.
              </h1>

              <p className="mt-5 max-w-xl text-base leading-relaxed text-zinc-600 sm:text-lg dark:text-zinc-400">
                FindIntern tracks direct company boards and freshly funded startups, scores roles you actually qualify
                for, and drafts Truth-Guarded resumes, cold emails, referral asks, and interview prep. You approve every send.
              </p>

              <HeroActions />

              <div className="mt-7 flex flex-wrap items-center gap-x-6 gap-y-2 text-xs text-zinc-500 dark:text-zinc-400">
                <span className="inline-flex items-center gap-1.5">
                  <Check className="size-3.5 text-emerald-500" /> Preview matches with no signup
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <Check className="size-3.5 text-emerald-500" /> Sends from your own Gmail
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <Check className="size-3.5 text-emerald-500" /> Free and open source · Bring your own free Gemini key
                </span>
              </div>
            </div>

            <HeroPreviewCard />
          </div>
        </section>

        {/* Source Strip */}
        <section
          aria-label="Where FindIntern looks"
          className="border-b border-separator bg-white/60 dark:bg-white/[0.015]"
        >
          <div className="mx-auto flex max-w-6xl flex-col gap-6 px-5 py-8 lg:flex-row lg:items-center lg:justify-between">
            <LiveStats />
            <div className="flex flex-wrap items-center gap-2 lg:max-w-xl lg:justify-end">
              <span className="mr-1 text-[13px] font-medium text-label-2">Pulled from</span>
              {SOURCES.map((s) => (
                <span
                  key={s}
                  className="rounded-full border border-separator bg-fill px-3 py-1 text-xs font-medium text-label-2"
                >
                  {s}
                </span>
              ))}
            </div>
          </div>
        </section>

        {/* Fresh openings */}
        <FreshOpenings
          heading={
            <SectionHeading
              eyebrow="Fresh openings"
              title="Internships posted this month"
              body="Straight from company career pages and job boards, refreshed through the day. Known unpaid ones are left out. Sign up to see which ones fit you."
            />
          }
        />

        {/* Instant Try Section */}
        <section id="try" className="mx-auto max-w-5xl scroll-mt-20 px-5 pt-20 pb-12">
          <SectionHeading
            eyebrow="Instant preview"
            title="See which internships fit you right now"
            body="Drop your resume or LinkedIn “Save to PDF” export. We score open listings in seconds using deterministic rules—nothing is stored on our servers."
          />
          <div className="mt-8 rounded-3xl border glass-thick p-6 sm:p-8">
            <TryIt />
          </div>
        </section>

        {/* How It Works */}
        <section id="how" className="mx-auto max-w-6xl scroll-mt-20 px-5 py-20">
          <SectionHeading
            eyebrow="Workflow"
            title="From hundreds of noisy listings to focused replies"
            body="Five minutes of setup. After that, review only what matches your skills, city, and stipend."
          />
          <ol className="mt-12 grid gap-4 md:grid-cols-2">
            {STEPS.map((step, i) => (
              <li
                key={step.title}
                className="flex flex-col gap-4 rounded-3xl border glass p-6 glass-interactive"
              >
                <div className="flex items-center justify-between">
                  <span className="flex size-10 items-center justify-center rounded-xl bg-tint/12 text-tint">
                    <step.icon className="size-5" />
                  </span>
                  <span className="text-[13px] font-semibold text-label-3">Step {i + 1}</span>
                </div>
                <div>
                  <h3 className="text-lg font-semibold tracking-tight text-zinc-900 dark:text-white">
                    {step.title}
                  </h3>
                  <p className="mt-1.5 text-sm leading-relaxed text-zinc-600 dark:text-zinc-400">
                    {step.body}
                  </p>
                </div>
              </li>
            ))}
          </ol>
        </section>

        {/* Features */}
        <section id="features" className="mx-auto max-w-6xl scroll-mt-20 px-5 pb-20">
          <SectionHeading
            eyebrow="Everything in one place"
            title="The whole search, not just a job list"
            body="Finding the role is the easy part. FindIntern also helps you reach the right person, follow up, and walk into the interview ready."
          />
          <ul className="stagger mt-12 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {FEATURES.map((f) => (
              <li
                key={f.title}
                className={`flex flex-col gap-4 rounded-3xl border glass p-6 ${f.wide ? "lg:col-span-2" : ""}`}
              >
                <span className={`flex size-10 items-center justify-center rounded-[11px] text-white shadow-sm ${f.tile}`}>
                  <f.icon className="size-5" />
                </span>
                <div>
                  <h3 className="text-[17px] font-semibold tracking-tight text-label">{f.title}</h3>
                  <p className="mt-1.5 text-sm leading-relaxed text-label-2">{f.body}</p>
                </div>
              </li>
            ))}
          </ul>
        </section>

        {/* Channels */}
        <section
          id="applying"
          className="scroll-mt-20 border-y border-separator bg-white/60 py-20 dark:bg-white/[0.015]"
        >
          <div className="mx-auto max-w-6xl px-5">
            <SectionHeading
              eyebrow="Applying"
              title="Every application goes the way that site allows"
              body="Some openings accept direct email; others require company ATS forms. FindIntern prepares everything transparently."
            />
            <div className="mt-12 grid gap-4 md:grid-cols-3">
              {CHANNELS.map((c) => (
                <div
                  key={c.title}
                  className="flex flex-col rounded-3xl border glass p-6"
                >
                  <div className="flex items-center justify-between">
                    <span className="flex size-9 items-center justify-center rounded-xl bg-fill-strong text-zinc-700 dark:text-zinc-300">
                      <c.icon className="size-4" />
                    </span>
                    <span className="rounded-full bg-fill-strong px-2.5 py-0.5 text-[11px] font-semibold text-label-2">{c.badge}</span>
                  </div>
                  <h3 className="mt-5 text-base font-semibold text-zinc-900 dark:text-white">{c.title}</h3>
                  <p className="mt-2 flex-1 text-sm leading-relaxed text-zinc-600 dark:text-zinc-400">{c.body}</p>
                  <div className="mt-6 flex items-center justify-between border-t border-separator pt-3.5 text-xs">
                    <span className="text-zinc-400">Your step</span>
                    <span className="font-medium text-zinc-900 dark:text-zinc-100">{c.you}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Comparison */}
        <section className="mx-auto max-w-6xl px-5 pt-20">
          <SectionHeading
            eyebrow="Why students switch"
            title="Built for replies, not mass-apply spam"
            body="Most tools either flood bloated job boards or blast AI-invented claims that recruiters spot in seconds."
          />
          <div className="mt-8 overflow-hidden rounded-3xl border glass">
            <div className="grid grid-cols-1 divide-y divide-separator md:grid-cols-3 md:divide-x md:divide-y-0">
              <div className="hidden bg-fill px-5 py-3.5 text-xs font-semibold text-label-2 md:block">
                What matters
              </div>
              <div className="hidden bg-fill px-5 py-3.5 text-xs font-semibold text-label-2 md:block">
                Typical boards &amp; auto-apply bots
              </div>
              <div className="hidden bg-tint/10 px-5 py-3.5 text-xs font-semibold text-tint md:block">
                FindIntern
              </div>
            </div>
            <div className="divide-y divide-separator">
              {COMPARE_ROWS.map((row) => (
                <div key={row.aspect} className="grid grid-cols-1 gap-2 px-5 py-4 text-sm md:grid-cols-3 md:gap-0 md:p-0">
                  <div className="font-semibold text-label md:px-5 md:py-4">{row.aspect}</div>
                  <div className="text-label-2 md:border-l md:border-separator md:px-5 md:py-4">
                    <span className="mr-1.5 text-xs font-medium text-label-3 md:hidden">Others:</span>
                    {row.others}
                  </div>
                  <div className="flex items-start gap-2 font-medium text-emerald-700 dark:text-emerald-300 md:border-l md:border-separator md:bg-tint/[0.04] md:px-5 md:py-4">
                    <Check className="mt-0.5 size-4 shrink-0 text-emerald-500" />
                    <span>{row.findintern}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Truth & Ethics */}
        <section id="honest" className="mx-auto grid max-w-6xl scroll-mt-20 items-start gap-12 px-5 py-20 lg:grid-cols-2">
          <div>
            <SectionHeading
              eyebrow="Trust & Guardrails"
              title="Your resume and cold emails stay true"
              body="Tailoring reorders and sharpens what you actually built. Any invented numbers, tools, or company claims are stripped automatically."
            />
            <div className="mt-8">
              <GuardDemoCard />
            </div>
          </div>

          <div className="rounded-2xl border glass p-6">
            <h3 className="flex items-center gap-2 text-lg font-semibold text-zinc-900 dark:text-white">
              <ShieldCheck className="size-5 text-emerald-500" />
              <span>What FindIntern refuses to do</span>
            </h3>
            <ul className="mt-5 flex flex-col divide-y divide-separator">
              {NEVER.map((item) => (
                <li key={item} className="flex items-start gap-3 py-3.5 text-sm text-zinc-700 dark:text-zinc-300">
                  <Ban className="mt-0.5 size-4 shrink-0 text-zinc-400 dark:text-zinc-500" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
            <p className="mt-5 border-t border-separator pt-4 text-xs leading-relaxed text-zinc-500 dark:text-zinc-400">
              Uses official ATS board APIs and robots-compliant public feeds with honest User-Agent identification.{" "}
              <a
                href={`${REPO_URL}/blob/main/docs/ethics.md`}
                className="font-medium text-zinc-800 underline underline-offset-4 hover:text-zinc-950 dark:text-zinc-200"
              >
                Read the full ethics spec
              </a>
              .
            </p>
          </div>
        </section>

        {/* Self-hosting */}
        <section className="mx-auto max-w-6xl px-5 py-20">
          <div className="grid items-center gap-10 rounded-[2rem] border glass-thick p-8 sm:p-12 lg:grid-cols-2">
            <div>
              <p className="mb-2.5 text-[15px] font-semibold text-tint">Self-hostable</p>
              <h2 className="text-3xl font-bold tracking-[-0.025em] text-label sm:text-4xl">
                Run it on your laptop, or host it for your college
              </h2>
              <p className="mt-3 text-base leading-relaxed text-label-2">
                Keep every resume, API key, and SMTP credential under your control. Coding clubs can deploy one shared
                instance restricted to college email domains.
              </p>
              <div className="mt-6 flex flex-wrap items-center gap-4">
                <a
                  href={`${REPO_URL}/blob/main/docs/self-hosting.md`}
                  className="inline-flex items-center gap-1.5 text-sm font-semibold text-tint underline-offset-4 hover:underline"
                >
                  Self-hosting guide <ArrowRight className="size-4" />
                </a>
                <a
                  href={REPO_URL}
                  target="_blank"
                  rel="noreferrer"
                  className="pressable inline-flex items-center gap-1.5 rounded-full border border-separator bg-fill px-3.5 py-1.5 text-xs font-semibold text-label hover:bg-fill-strong"
                >
                  <Star className="size-3.5 fill-amber-400 text-amber-400" />
                  <span>Star the repo</span>
                </a>
              </div>
            </div>

            <div className="overflow-hidden rounded-2xl border border-white/10 bg-[#111114] shadow-elevated">
              <div className="flex items-center justify-between border-b border-white/[0.08] px-4 py-2.5">
                <div className="flex items-center gap-1.5">
                  <span className="size-2.5 rounded-full bg-[#ff5f57]" />
                  <span className="size-2.5 rounded-full bg-[#febc2e]" />
                  <span className="size-2.5 rounded-full bg-[#28c840]" />
                </div>
                <span className="flex items-center gap-1.5 text-[11px] text-zinc-500">
                  <Terminal className="size-3" /> Terminal
                </span>
                <span className="w-8" />
              </div>
              <div className="overflow-x-auto p-5 font-mono text-[13px] leading-7 text-zinc-300">
                <p>
                  <span className="text-zinc-600 select-none">$ </span>
                  git clone {REPO_URL.replace("https://", "")}.git
                </p>
                <p>
                  <span className="text-zinc-600 select-none">$ </span>cd FindInternship
                </p>
                <p>
                  <span className="text-zinc-600 select-none">$ </span>./scripts/init-env.sh
                </p>
                <p className="text-emerald-400">
                  <span className="text-zinc-600 select-none">$ </span>docker compose up --build
                </p>
              </div>
            </div>
          </div>
        </section>

        <LandingReviewsSection />

        {/* FAQ */}
        <section id="faq" className="mx-auto max-w-3xl scroll-mt-20 px-5 py-20">
          <SectionHeading eyebrow="FAQ" title="Questions & honest answers" />
          <div className="mt-8 divide-y divide-separator rounded-3xl border glass px-6">
            {FAQ.map((item) => (
              <details key={item.q} className="group py-4">
                <summary className="cursor-pointer list-none font-medium text-zinc-900 marker:hidden dark:text-white">
                  <span className="flex items-center justify-between gap-4">
                    <span>{item.q}</span>
                    <span
                      aria-hidden
                      className="flex size-6 shrink-0 items-center justify-center rounded-lg text-zinc-400 transition-transform group-open:rotate-45"
                    >
                      +
                    </span>
                  </span>
                </summary>
                <p className="mt-2.5 text-sm leading-relaxed text-zinc-600 dark:text-zinc-400">{item.a}</p>
              </details>
            ))}
          </div>
        </section>

        {/* Final CTA */}
        <section className="mx-auto max-w-6xl px-5 pb-24">
          <div className="relative overflow-hidden rounded-[2rem] border glass-thick px-6 py-14 text-center sm:px-12">
            <h2 className="relative mx-auto max-w-2xl text-3xl font-bold tracking-[-0.025em] text-label sm:text-4xl">
              Set it up once. Then just review your short list.
            </h2>
            <p className="relative mx-auto mt-3 max-w-lg text-base text-label-2">
              Have your resume PDF handy. Setup takes about five minutes, and it&apos;s free.
            </p>
            <div className="relative mt-8 flex flex-wrap items-center justify-center gap-3">
              <FinalCtaButton />
            </div>
          </div>
        </section>
      </main>

      <SiteFooter />
    </div>
  );
}
