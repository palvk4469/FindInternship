import type { Metadata } from "next";

import { OfferCheck } from "@/components/features/offer-check";
import { SiteFooter, SiteHeader } from "@/components/site-chrome";

export const metadata: Metadata = {
  title: "Is this internship offer real?",
  description:
    "Paste an internship offer, message or listing and see which scam red flags it has. Free, no login, nothing stored.",
};

export default function CheckPage() {
  return (
    <div className="flex flex-1 flex-col bg-fill">
      <SiteHeader />
      <main className="mx-auto w-full max-w-4xl flex-1 px-5 py-12">
        <p className="mb-2 text-[15px] font-semibold text-tint">
          Safety check
        </p>
        <h1 className="text-3xl font-bold tracking-tight text-zinc-900 sm:text-4xl dark:text-white">
          Is this internship offer real?
        </h1>
        <p className="mt-3 max-w-2xl leading-relaxed text-zinc-600 dark:text-zinc-400">
          Got an offer on WhatsApp, Telegram, or email that asks for fees or looks suspicious? Paste it here to check for
          scam warning signs. No login, nothing stored.
        </p>
        <div className="mt-8 rounded-3xl border glass p-6 sm:p-8">
          <OfferCheck />
        </div>
      </main>
      <SiteFooter />
    </div>
  );
}
