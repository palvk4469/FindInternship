"use client";

import { PreferencesForm } from "@/components/features/preferences-form";

export default function PreferencesPage() {
  return (
    <div className="flex flex-col gap-6">
      <h1 className="text-2xl font-semibold">Preferences</h1>
      <PreferencesForm />
    </div>
  );
}
