import Link from "next/link";

export default function AuthLayout({ children }: LayoutProps<"/">) {
  return (
    <div className="relative flex min-h-screen flex-col items-center justify-center bg-zinc-50/70 px-4 py-12 dark:bg-zinc-950">
      <div className="mb-8 flex flex-col items-center text-center">
        <Link href="/" className="flex items-center gap-2.5 transition hover:opacity-90">
          <div className="flex size-9 items-center justify-center rounded-xl bg-zinc-900 font-bold text-sm tracking-tight text-white dark:bg-white dark:text-zinc-950">
            FI
          </div>
          <span className="text-xl font-bold tracking-tight text-zinc-900 dark:text-white">
            FindIntern
          </span>
        </Link>
        <p className="mt-1.5 text-xs text-zinc-500">
          Internship &amp; job applications, with you in control
        </p>
      </div>

      <div className="w-full max-w-sm rounded-2xl border border-zinc-200/80 bg-white p-8 shadow-xs dark:border-zinc-800/80 dark:bg-zinc-900">
        {children}
      </div>

      <div className="mt-8 text-center text-xs text-zinc-400">
        <Link href="/" className="hover:text-zinc-600 dark:hover:text-zinc-300">
          ← Back to home
        </Link>
      </div>
    </div>
  );
}
