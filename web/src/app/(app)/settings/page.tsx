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

export default function SettingsPage() {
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
        <Link href="/sources">
          <Button variant="secondary" size="sm" icon={<Database className="size-3.5" />}>
            Job sources
          </Button>
        </Link>
      </div>
      <EmailSettings />
      <ReplyTracking />
      <AISettings />
      <NotificationSettings />
      <SavedAnswers />
      <ExtensionTokens />
      <AccountPanel />
    </div>
  );
}
