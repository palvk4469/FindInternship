"use client";

import { useState } from "react";

import { FactsEditor } from "@/components/features/facts-editor";
import { ResumeManager } from "@/components/features/resume-manager";

export default function ResumesPage() {
  const [version, setVersion] = useState(0);
  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-zinc-900 dark:text-white">
          Resume Manager
        </h1>
        <p className="mt-1 text-sm text-zinc-500">
          Upload base PDF resumes. FindIntern reads them into facts for you to confirm, then tailors a resume for each job.
        </p>
      </div>
      <ResumeManager onChange={() => setVersion((v) => v + 1)} />
      <FactsEditor reloadKey={version} />
    </div>
  );
}
