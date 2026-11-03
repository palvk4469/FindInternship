"use client";

import { useState } from "react";

import { FactsEditor } from "@/components/features/facts-editor";
import { ResumeManager } from "@/components/features/resume-manager";

export default function ResumesPage() {
  const [version, setVersion] = useState(0);
  return (
    <div className="flex flex-col gap-6">
      <h1 className="text-2xl font-semibold">Resumes</h1>
      <ResumeManager onChange={() => setVersion((v) => v + 1)} />
      <FactsEditor reloadKey={version} />
    </div>
  );
}
