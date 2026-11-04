"use client";

import Link from "next/link";
import { FileText } from "lucide-react";

import { FactsEditor } from "@/components/features/facts-editor";
import { ProfileForm } from "@/components/features/profile-form";
import { Button } from "@/components/ui";

export default function ProfilePage() {
  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-zinc-900 dark:text-white">
            Profile &amp; Fact Bank
          </h1>
          <p className="mt-1 text-sm text-zinc-500">
            Your contact details and the facts FindIntern may use. Resumes are built from these, and added claims it detects are undone.
          </p>
        </div>
        <Link href="/resumes">
          <Button variant="secondary" size="sm" icon={<FileText className="size-3.5" />}>
            Manage resumes
          </Button>
        </Link>
      </div>
      <ProfileForm />
      <FactsEditor />
    </div>
  );
}
