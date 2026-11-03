import Link from "next/link";

const steps = [
  {
    title: "Tell us what you want",
    body: "Roles, locations, stipend, graduation year. Upload the resumes you already have.",
  },
  {
    title: "We find and match",
    body: "Listings from Internshala, Careerlift, company career pages and more, scored against your profile.",
  },
  {
    title: "Tailored, never invented",
    body: "Each resume is reordered and reworded for the job, using only facts you have confirmed.",
  },
  {
    title: "You stay in control",
    body: "Safe applications go out automatically. Anything that needs you lands in your inbox, ready to submit.",
  },
];

export default function Home() {
  return (
    <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col gap-16 px-6 py-10">
      <nav className="flex items-center justify-between">
        <span className="font-semibold">FindIntern</span>
        <div className="flex items-center gap-4 text-sm">
          <Link href="/login" className="opacity-80 hover:opacity-100">Log in</Link>
          <Link href="/signup" className="rounded-lg bg-zinc-900 px-4 py-2 font-medium text-white dark:bg-white dark:text-zinc-900">
            Get started
          </Link>
        </div>
      </nav>
      <section className="flex flex-col gap-6">
        <span className="w-fit rounded-full border px-3 py-1 text-sm opacity-70">
          Open source · Self-hosted · Privacy-first
        </span>
        <h1 className="text-4xl font-semibold tracking-tight sm:text-6xl">
          Internship applications on autopilot.
          <br />
          <span className="opacity-60">With you in the driver&apos;s seat.</span>
        </h1>
        <p className="max-w-2xl text-lg opacity-80">
          FindIntern finds internships and jobs that fit you, tailors your resume for each one, applies
          where it safely can, and never applies to the same job twice.
        </p>
      </section>
      <section className="grid gap-6 sm:grid-cols-2">
        {steps.map((step, i) => (
          <div key={step.title} className="rounded-2xl border p-6">
            <div className="mb-2 text-sm opacity-60">Step {i + 1}</div>
            <h2 className="mb-2 text-xl font-medium">{step.title}</h2>
            <p className="opacity-80">{step.body}</p>
          </div>
        ))}
      </section>
    </main>
  );
}
