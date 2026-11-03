"use client";

import Link from "next/link";

import { AccountPanel } from "@/components/features/account-panel";
import {
  AISettings,
  EmailSettings,
  ExtensionTokens,
  NotificationSettings,
  SavedAnswers,
} from "@/components/features/integrations";

export default function SettingsPage() {
  return (
    <div className="flex flex-col gap-6">
      <div className="flex items-end justify-between">
        <h1 className="text-2xl font-semibold">Settings</h1>
        <Link href="/sources" className="text-sm font-medium underline">Job sources →</Link>
      </div>
      <EmailSettings />
      <AISettings />
      <NotificationSettings />
      <SavedAnswers />
      <ExtensionTokens />
      <AccountPanel />
    </div>
  );
}
