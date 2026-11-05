import type { Metadata } from "next";

import { OfferCheck } from "@/components/features/offer-check";
import { SiteFooter, SiteLogo } from "@/components/site-chrome";

export const metadata: Metadata = {
  title: "Is this internship offer real?",
  description:
    "Paste an internship offer, message or listing and see which scam red flags it has. Free, no login, nothing stored.",
};

export default function CheckPage() {
  return (
    <div className="flex flex-1 flex-col bg-white dark:bg-zinc-950">
      <header className="mx-auto w-full max-w-3xl px-5 py-5"><SiteLogo /></header>
      <main className="mx-auto w-full max-w-3xl flex-1 px-5 py-8">
        <h1 className="text-3xl font-semibold tracking-tight text-zinc-900 dark:text-white">
          Is this internship offer real?
        </h1>
        <p className="mt-3 leading-relaxed text-zinc-600 dark:text-zinc-400">
          Got an offer on WhatsApp, Telegram or email that asks for money, or seems too good to be true? Paste it
          here and see which warning signs it has. No login, and nothing you paste is kept.
        </p>
        <div className="mt-8"><OfferCheck /></div>
      </main>
      <SiteFooter />
    </div>
  );
}
