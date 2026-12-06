"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";

import { Alert, Skeleton } from "@/components/ui";
import { errorMessage } from "@/lib/api";
import { startOutreach } from "@/lib/outreach";

/** /outreach/new?job=<id>: draft an email about a job, then open it. */
function NewOutreach() {
  const router = useRouter();
  const job = useSearchParams().get("job");
  const [error, setError] = useState<string | null>(null);
  const started = useRef(false);

  useEffect(() => {
    if (!job || started.current) return;
    started.current = true;
    startOutreach({ job_id: job })
      .then((id) => router.replace(`/outreach?id=${id}`))
      .catch((err) => setError(errorMessage(err)));
  }, [job, router]);

  if (!job) return <Alert tone="error">Pick a job to write about.</Alert>;
  return error ? <Alert tone="error">{error}</Alert> : <Skeleton className="h-40" />;
}

export default function NewOutreachPage() {
  return (
    <Suspense>
      <NewOutreach />
    </Suspense>
  );
}
