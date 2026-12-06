"use client";

import Link from "next/link";
import { ExternalLink, Key } from "lucide-react";

import { Alert, Button } from "@/components/ui";

/** Shown when the user's shared daily AI quota runs out so they can add a free personal Gemini key. */
export function ByoAiBanner({ compact = false }: { compact?: boolean }) {
  return (
    <Alert tone="warning">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0 flex-1">
          <p className="font-semibold">
            Today&apos;s free shared AI allowance is used up.
          </p>
          <p className="mt-0.5 text-xs opacity-90">
            Add your own free Gemini key in Settings for unlimited AI—it takes 2 minutes.
            {!compact && " Job browsing, tracker, Practice, and Referrals keep working normally."}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Link href="/settings#ai">
            <Button size="sm" icon={<Key className="size-3.5" />}>
              Add free Gemini key
            </Button>
          </Link>
          <a
            href="https://aistudio.google.com/apikey"
            target="_blank"
            rel="noreferrer"
          >
            <Button size="sm" variant="secondary" icon={<ExternalLink className="size-3.5" />}>
              Get key
            </Button>
          </a>
        </div>
      </div>
    </Alert>
  );
}
