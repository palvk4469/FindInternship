"use client";

import { Suspense } from "react";

import { OutreachBoard } from "@/components/features/outreach-board";

export default function OutreachPage() {
  return (
    <Suspense>
      <OutreachBoard />
    </Suspense>
  );
}
