"use client";

import Link from "next/link";
import { Database } from "lucide-react";

import { AccountPanel } from "@/components/features/account-panel";
import {
  AISettings,
  EmailSettings,
  ExtensionTokens,
  NotificationSettings,
  ReplyTracking,
  SavedAnswers,
} from "@/components/features/integrations";
import { Button } from "@/components/ui";
import { useAuth } from "@/lib/auth";

const SECTIONS = [
  { id: "email", label: "Email", Panel: EmailSettings },
  { id: "replies", label: "Reply tracking", Panel: ReplyTracking },
  { id: "ai", label: "AI", Panel: AISettings },
  { id: "notifications", label: "Notifications", Panel: NotificationSettings },
  { id: "answers", label: "Saved answers", Panel: SavedAnswers },
  { id: "extension", label: "Extension", Panel: ExtensionTokens },
  { id: "account", label: "Account & security", Panel: AccountPanel },
];

export default function SettingsPage() {
  const { user } = useAuth();
  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-zinc-900 dark:text-white">
            Settings &amp; Integrations
          </h1>
          <p className="mt-1 text-sm text-zinc-500">
            Your email account, AI provider, notifications and browser extension.
          </p>
        </div>
        {/* Job sources are run by the admin; students would only see an error there. */}
        {user?.is_admin && (
          <Link href="/sources">
            <Button variant="secondary" size="sm" icon={<Database className="size-3.5" />}>
              Job sources
            </Button>
          </Link>
        )}
      </div>

      <nav aria-label="Settings sections" className="-mx-1 flex gap-2 overflow-x-auto px-1 pb-1">
        {SECTIONS.map((s) => (
          <a
            key={s.id}
            href={`#${s.id}`}
            className="pressable shrink-0 rounded-full border border-separator px-3.5 py-1.5 text-[13px] font-medium text-label-2 hover:bg-fill hover:text-label"
          >
            {s.label}
          </a>
        ))}
      </nav>

      {SECTIONS.map(({ id, Panel }) => (
        <section key={id} id={id} className="scroll-mt-24">
          <Panel />
        </section>
      ))}
    </div>
  );
}
