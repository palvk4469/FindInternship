"use client";

import { Suspense } from "react";

import { ReferralBoard } from "@/components/features/referral-board";

export default function ReferralsPage() {
  return (
    <Suspense>
      <ReferralBoard />
    </Suspense>
  );
}
