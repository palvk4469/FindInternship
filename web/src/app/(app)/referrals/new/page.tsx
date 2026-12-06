"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";

import { Alert, Skeleton } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import type { ReferralLead } from "@/lib/referrals";

/** /referrals/new?job=<id>: start a referral lead for a job (or open the one you have), then show it. */
function NewReferral() {
  const router = useRouter();
  const job = useSearchParams().get("job");
  const [error, setError] = useState<string | null>(null);
  const started = useRef(false);

  useEffect(() => {
    if (!job || started.current) return;
    started.current = true;
    api<ReferralLead>("/referrals", { json: { job_id: job } })
      .then((lead) => router.replace(`/referrals?id=${lead.id}`))
      .catch((err) => setError(errorMessage(err)));
  }, [job, router]);

  if (!job) return <Alert tone="error">Pick a job to ask about.</Alert>;
  return error ? <Alert tone="error">{error}</Alert> : <Skeleton className="h-40" />;
}

export default function NewReferralPage() {
  return (
    <Suspense>
      <NewReferral />
    </Suspense>
  );
}
