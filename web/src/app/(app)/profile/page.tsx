"use client";

import Link from "next/link";

import { FactsEditor } from "@/components/features/facts-editor";
import { ProfileForm } from "@/components/features/profile-form";

export default function ProfilePage() {
  return (
    <div className="flex flex-col gap-6">
      <div className="flex items-end justify-between">
        <h1 className="text-2xl font-semibold">Profile</h1>
        <Link href="/resumes" className="text-sm font-medium underline">Manage resumes →</Link>
      </div>
      <ProfileForm />
      <FactsEditor />
    </div>
  );
}
