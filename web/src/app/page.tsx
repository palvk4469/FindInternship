import type { Metadata } from "next";
import { ArrowRight, Ban } from "lucide-react";

import {
  FinalCtaButton,
  FreshOpenings,
  GuardDemoCard,
  HeroActions,
  LandingReviewsSection,
  LiveStats,
} from "@/components/landing-showcase";
import { TryIt } from "@/components/features/try-it";
import { SiteFooter, SiteHeader } from "@/components/site-chrome";
import { REPO_URL } from "@/lib/site";

export const metadata: Metadata = {
  title: { absolute: "FindIntern: internships and fresher jobs that fit your resume, free and open source" },
};

const SOURCES = "Internshala, Greenhouse, Lever, Ashby, SmartRecruiters, Recruitee, Workable, Breezy HR, funding news and Hacker News hiring threads";

/** Everything else FindIntern does, as a plain list: no icons, no tiles. */
const MORE = [
  { title: "Startups hiring right now", body: "Fresh funding rounds and Hacker News hiring posts, so you can write before a job is even posted." },
  { title: "Cold emails in your voice", body: "Drafted from your real projects and the company's news, sent from your own Gmail, with polite follow-ups that stop when someone replies." },
  { title: "Referral asks", body: "Paste a hiring post and get a short, honest ask. Track it from “to ask” to “referred”." },
  { title: "Interview prep on a yes", body: "A positive reply opens a prep pack: the company's news, the role against your facts, likely questions." },
  { title: "Coding profile tracker", body: "Codeforces, AtCoder and LeetCode stats in one heatmap, with weak topics called out." },
  { title: "Scam and fee checks", body: "Listings that ask for money, or offers that look fake, are flagged before you spend a day on them." },
];

const NEVER = [
  "Add a skill, number or employer you didn't confirm",
  "Send anything without your approval or your own auto rule",
  "Log in to LinkedIn, Internshala or Naukri for you",
  "Solve CAPTCHAs or get around bot protection",
  "Apply to the same opening twice",
];

// The promises behind "free": stated once, plainly, where students compare tools.
const PROMISES = [
  {
    title: "Free, all of it.",
    body: "Tools that apply for you usually charge ₹99 to ₹1,999 a month. Here every feature is free, with no limit on applications and nothing held back for a paid plan.",
  },
  {
    title: "Nothing goes out unless you say so.",
    body: "You check each email and form before it's sent, or switch on auto mode for your strongest matches, with a daily cap you set. Every application gets a receipt: when it went, to whom, and exactly what it said.",
  },
  {
    title: "Your accounts stay safe.",
    body: "FindIntern never mass-applies, and never fills forms where a site's rules forbid it, so your Internshala or LinkedIn profile isn't put at risk.",
  },
];

const FAQ = [
  {
    q: "Is it free?",
    a: "Yes, completely: no premium plan, no card, no cap on applications. FindIntern is open source under the MIT license. Matching, resume reading, scam checks and outreach all work without AI. A shared AI allowance is included, or add your own key (Gemini has a free tier).",
  },
  {
    q: "I have work experience. Is it for me?",
    a: "Yes. FindIntern counts your years of work from your resume (internships don't count) and shows full-time roles at your level, with salaries in LPA. Jobs asking for much more experience are hidden. Forms get your current CTC, expected CTC and notice period if you add them.",
  },
  {
    q: "Will it apply to jobs without asking me?",
    a: "Not unless you turn that on. By default nothing is sent until you press Send. Auto mode only acts on strong matches, within daily limits you set.",
  },
  {
    q: "Could it put something false on my resume?",
    a: "No. Names, titles, dates and grades come only from facts you confirmed. Anything the AI adds (a number, a skill, a claim about the company) is removed and shown to you.",
  },
  {
    q: "Is my email password safe?",
    a: "Use a Gmail or Outlook app password, not your main one. It's encrypted at rest and never shown again, and reply tracking opens your inbox read-only.",
  },
  {
    q: "Why do I submit some forms myself?",
    a: "Most company portals use CAPTCHAs, and getting around them is against our rules. The browser extension fills the fields and attaches your PDF; you check and press Submit.",
  },
  {
    q: "Who can see my data?",
    a: "Only the FindIntern instance you sign up on, which can be your own machine. Recruiters see only what you send. You can export or delete everything at any time.",
  },
];

/** A real screenshot of the app, in the visitor's theme. Pre-sized WebP, so the server does no
 *  image work; the hidden theme's copy is lazy and never downloads. */
function Shot({
  name,
  alt,
  width,
  height,
  priority = false,
  className = "",
}: {
  name: string;
  alt: string;
  width: number;
  height: number;
  priority?: boolean;
  className?: string;
}) {
  return (
    <>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src={`/shots/${name}-light.webp`}
        alt={alt}
        width={width}
        height={height}
        loading={priority ? "eager" : "lazy"}
        fetchPriority={priority ? "high" : undefined}
        decoding="async"
        className={`${className} dark:hidden`}
      />
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src={`/shots/${name}-dark.webp`}
        alt={alt}
        width={width}
        height={height}
        loading="lazy"
        decoding="async"
        className={`${className} hidden dark:block`}
      />
    </>
  );
}

function Feature({
  title,
  body,
  children,
  flip = false,
  wide = false,
}: {
  title: string;
  body: React.ReactNode;
  children: React.ReactNode;
  flip?: boolean;
  /** Text above a full-width picture, for wide screenshots. */
  wide?: boolean;
}) {
  if (wide) {
    return (
      <div className="flex flex-col gap-10">
        <div className="grid gap-4 lg:grid-cols-2 lg:gap-16">
          <h3 className="text-3xl font-bold tracking-[-0.03em] text-label sm:text-4xl">{title}</h3>
          <div className="text-base leading-relaxed text-label-2 sm:text-lg">{body}</div>
        </div>
        {children}
      </div>
    );
  }
  return (
    <div className="grid items-center gap-10 lg:grid-cols-2 lg:gap-16">
      <div className={flip ? "lg:order-2" : ""}>
        <h3 className="text-3xl font-bold tracking-[-0.03em] text-label sm:text-4xl">{title}</h3>
        <div className="mt-4 max-w-md text-base leading-relaxed text-label-2 sm:text-lg">{body}</div>
      </div>
      <div className={flip ? "lg:order-1" : ""}>{children}</div>
    </div>
  );
}

export default function Home() {
  return (
    <div className="flex flex-1 flex-col bg-fill">
      <SiteHeader />

      <main className="flex-1">
        {/* Hero: one sentence, then the product itself. */}
        <section className="mx-auto max-w-6xl px-5 pt-16 text-center sm:pt-24">
          <h1 className="mx-auto max-w-4xl text-[2.4rem] leading-[1.04] whitespace-nowrap min-[400px]:text-[2.75rem] font-bold tracking-[-0.045em] text-label sm:text-7xl lg:text-[5.25rem]">
            Your resume in.
            <br />
            <span className="text-tint">Internships out.</span>
          </h1>
          <p className="mx-auto mt-6 max-w-2xl text-lg leading-relaxed text-label-2 sm:text-xl">
            FindIntern reads your resume, checks every open internship and fresher job on company career pages and job boards, and
            shows the ones you can actually get.
          </p>
          <p className="mx-auto mt-3 text-base font-semibold text-label sm:text-lg">
            ₹0 for every student. No premium plan, no card, no cap on applications.
          </p>
          <p className="mx-auto mt-2 max-w-xl text-sm text-label-2">
            Working already? Upload your resume: FindIntern reads your experience and shows roles at your level.
          </p>
          <HeroActions />
          <LiveStats />

          <div className="relative mx-auto mt-14 max-w-5xl sm:mb-12">
            <Shot
              name="matches-desktop"
              alt="The FindIntern matches page: openings ranked by fit, each with the reasons it fits."
              width={1280}
              height={800}
              priority
              className="w-full rounded-2xl border border-separator shadow-elevated max-sm:hidden"
            />
            <Shot
              name="matches-phone"
              alt="FindIntern matches on a phone."
              width={390}
              height={844}
              priority
              className="mx-auto w-[78%] max-w-[320px] rounded-[2rem] border border-separator shadow-elevated sm:absolute sm:-right-4 sm:-bottom-10 sm:w-[24%] lg:-right-10"
            />
          </div>
        </section>

        <FreshOpenings
          heading={
            <div className="max-w-2xl">
              <h2 className="text-3xl font-bold tracking-[-0.03em] text-label sm:text-5xl">Posted this month.</h2>
              <p className="mt-3 text-base leading-relaxed text-label-2 sm:text-lg">
                Straight from company career pages. Known unpaid ones are left out.
              </p>
            </div>
          }
        />

        {/* Why free matters: the promises, in one plain band. */}
        <section aria-labelledby="free" className="border-y border-separator bg-surface px-5 py-20">
          <div className="mx-auto max-w-6xl">
            <h2 id="free" className="max-w-2xl text-3xl font-bold tracking-[-0.03em] text-label sm:text-5xl">
              No trial. No catch.
            </h2>
            <dl className="mt-10 grid gap-x-12 gap-y-8 sm:grid-cols-3">
              {PROMISES.map((p) => (
                <div key={p.title}>
                  <dt className="text-[17px] font-semibold text-label">{p.title}</dt>
                  <dd className="mt-2 text-[15px] leading-relaxed text-label-2">{p.body}</dd>
                </div>
              ))}
            </dl>
          </div>
        </section>

        {/* What it does, one idea at a time. */}
        <section id="how" className="mx-auto flex max-w-6xl scroll-mt-20 flex-col gap-24 px-5 py-28">
          <Feature
            wide
            title="Only what you can get."
            body={
              <>
                <p>
                  Wrong city, wrong batch, unpaid or already closed: those never reach you. Every match says why it
                  fits and what&apos;s missing, so you know where to spend your evening.
                </p>
                <p className="mt-4 text-sm text-label-3">Pulled from {SOURCES}.</p>
              </>
            }
          >
            <Shot
              name="match-card"
              alt="One match on FindIntern: the fit score, why it fits and what's missing."
              width={720}
              height={228}
              className="w-full rounded-3xl border border-separator shadow-elevated"
            />
          </Feature>

          <Feature
            flip
            title="Apply in two taps."
            body={
              <p>
                Each application goes the way that company takes it. FindIntern prepares a resume and cover letter
                for that one job; you check them and press Send.
              </p>
            }
          >
            <ul className="divide-y divide-separator rounded-3xl border border-separator bg-surface">
              {[
                ["Email", "Sent from your own Gmail or Outlook, with your PDF attached.", "You press Send"],
                ["Greenhouse, Lever, Ashby", "The browser extension fills the form and attaches your PDF.", "You press Submit"],
                ["Internshala and other sites", "Your cover letter is copied as you tap Apply; on a computer the extension pastes it in.", "You press Submit"],
              ].map(([where, what, you]) => (
                <li key={where} className="flex flex-col gap-1 p-5 sm:p-6">
                  <span className="text-[17px] font-semibold text-label">{where}</span>
                  <span className="text-sm leading-relaxed text-label-2">{what}</span>
                  <span className="mt-1 text-xs font-medium text-tint">{you}</span>
                </li>
              ))}
            </ul>
          </Feature>

          <Feature
            title="Never a made-up line."
            body={
              <>
                <p>
                  Tailoring reorders and sharpens what you actually built. A number, skill or claim the AI adds is
                  taken out before anything is sent, and you see what was removed.
                </p>
                <ul className="mt-6 flex flex-col gap-2.5 text-sm">
                  {NEVER.map((item) => (
                    <li key={item} className="flex items-start gap-2.5 text-label-2">
                      <Ban className="mt-0.5 size-4 shrink-0 text-label-3" />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              </>
            }
          >
            <GuardDemoCard />
          </Feature>

          <Feature
            flip
            title="New ones come to you."
            body={
              <p>
                Three picks every morning on Telegram, a daily email, or instant alerts when a company you follow
                posts. Add FindIntern to your home screen and it opens like an app.
              </p>
            }
          >
            <Shot
              name="dashboard-phone"
              alt="The FindIntern dashboard on a phone, with the best matches at the top."
              width={390}
              height={844}
              className="mx-auto w-[78%] max-w-[320px] rounded-[2rem] border border-separator shadow-elevated"
            />
          </Feature>
        </section>

        {/* Try it: a full-width band, the one place without the app's chrome. */}
        <section id="try" className="scroll-mt-20 bg-zinc-950 px-5 py-24 text-white">
          <div className="mx-auto max-w-4xl">
            <h2 className="text-4xl font-bold tracking-[-0.035em] sm:text-6xl">Try it with your resume.</h2>
            <p className="mt-4 max-w-xl text-lg text-zinc-400">
              No account needed. We check it against open listings in a few seconds and don&apos;t keep the file.
            </p>
            <div className="mt-10 rounded-3xl bg-surface p-6 text-label sm:p-8">
              <TryIt />
            </div>
          </div>
        </section>

        {/* The rest, as a list. */}
        <section className="mx-auto max-w-6xl px-5 py-28">
          <h2 className="max-w-2xl text-3xl font-bold tracking-[-0.03em] text-label sm:text-5xl">
            And the rest of the search.
          </h2>
          <dl className="mt-12 grid gap-x-12 sm:grid-cols-2 lg:grid-cols-3">
            {MORE.map((m) => (
              <div key={m.title} className="border-t border-separator py-6">
                <dt className="text-[17px] font-semibold text-label">{m.title}</dt>
                <dd className="mt-2 text-sm leading-relaxed text-label-2">{m.body}</dd>
              </div>
            ))}
          </dl>
        </section>

        {/* Who made it. */}
        <section className="border-y border-separator bg-surface px-5 py-24">
          <div className="mx-auto max-w-3xl">
            <p className="text-2xl leading-snug font-semibold tracking-[-0.02em] text-label sm:text-3xl">
              Built by a student at NIT Arunachal Pradesh, because finding an internship shouldn&apos;t take a
              hundred tabs. It&apos;s open source, so you can see exactly what it does with your resume, and run it
              yourself for your college.
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-x-6 gap-y-3 text-sm font-semibold">
              <a href={REPO_URL} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1.5 text-tint hover:underline">
                Code on GitHub <ArrowRight className="size-4" />
              </a>
              <a href={`${REPO_URL}/blob/main/docs/self-hosting.md`} className="inline-flex items-center gap-1.5 text-tint hover:underline">
                Self-hosting guide <ArrowRight className="size-4" />
              </a>
              <a href={`${REPO_URL}/blob/main/docs/ethics.md`} className="inline-flex items-center gap-1.5 text-tint hover:underline">
                How we treat job sites <ArrowRight className="size-4" />
              </a>
            </div>
          </div>
        </section>

        <LandingReviewsSection />

        <section id="faq" className="mx-auto max-w-3xl scroll-mt-20 px-5 pb-24">
          <h2 className="text-3xl font-bold tracking-[-0.03em] text-label sm:text-5xl">Questions.</h2>
          <div className="mt-8 divide-y divide-separator border-y border-separator">
            {FAQ.map((item) => (
              <details key={item.q} className="group py-5">
                <summary className="cursor-pointer list-none text-[17px] font-medium text-label marker:hidden">
                  <span className="flex items-center justify-between gap-4">
                    <span>{item.q}</span>
                    <span aria-hidden className="text-xl text-label-3 transition-transform group-open:rotate-45">
                      +
                    </span>
                  </span>
                </summary>
                <p className="mt-3 text-[15px] leading-relaxed text-label-2">{item.a}</p>
              </details>
            ))}
          </div>
        </section>

        <section className="mx-auto max-w-6xl px-5 pb-28 text-center">
          <h2 className="mx-auto max-w-3xl text-4xl font-bold tracking-[-0.04em] text-label sm:text-6xl">
            Upload once.
            <br />
            Check your matches.
          </h2>
          <p className="mx-auto mt-4 max-w-md text-lg text-label-2">Takes about a minute. Free and open source.</p>
          <div className="mt-9 flex justify-center">
            <FinalCtaButton />
          </div>
        </section>
      </main>

      <SiteFooter />
    </div>
  );
}
