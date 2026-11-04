"use client";

import { PreferencesForm } from "@/components/features/preferences-form";

export default function PreferencesPage() {
  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-zinc-900 dark:text-white">
          Targeting &amp; Match Preferences
        </h1>
        <p className="mt-1 text-sm text-zinc-500">
          Define the roles, locations, minimum stipends, and automation caps that govern matching and applying.
        </p>
      </div>
      <PreferencesForm />
    </div>
  );
}
