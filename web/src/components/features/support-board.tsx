"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import {
  ArrowLeft,
  Check,
  Cpu,
  ExternalLink,
  GitPullRequest,
  Globe,
  Heart,
  MessageSquareHeart,
  Server,
  Share2,
  ShieldCheck,
  Sparkles,
  Star,
  Trash2,
} from "lucide-react";

import { GlassButton, GlassCard } from "@/components/liquid-glass";
import { Alert, Badge, Button, Input, Skeleton, Textarea, Toggle, cx } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { timeAgo } from "@/lib/format";
import { REPO_URL } from "@/lib/site";
import type {
  Profile,
  SupportAction,
  SupportChannel,
  SupportKind,
  SupportMilestone,
  SupportPurpose,
  SupportSummary,
  User,
} from "@/lib/types";

const PRESET_AMOUNTS: { amount: number; label: string; hint: string; purpose: SupportPurpose }[] = [
  { amount: 99, label: "₹99", hint: "AI API key", purpose: "ai_credits" },
  { amount: 299, label: "₹299", hint: "Server hosting", purpose: "hosting" },
  { amount: 999, label: "₹999", hint: "Domain & infra", purpose: "domain" },
];

const PURPOSES: { value: SupportPurpose; label: string }[] = [
  { value: "hosting", label: "Server hosting" },
  { value: "ai_credits", label: "Shared AI key" },
  { value: "domain", label: "Domain & DNS" },
  { value: "general", label: "Wherever needed" },
];

const PURPOSE_LABELS: Record<string, string> = Object.fromEntries(
  PURPOSES.map((p) => [p.value, p.label]),
);

const INFRA_COSTS = [
  {
    icon: Globe,
    title: "Domain & DNS",
    detail: "Annual domain registration and TLS so links stay reachable.",
    badge: "Yearly",
    tone: "text-sky-600 bg-sky-500/12 dark:text-sky-400",
  },
  {
    icon: Server,
    title: "Hosting, DB & Workers",
    detail: "VPS compute for PostgreSQL, Redis, daily ATS crawlers, and browser form reading.",
    badge: "Monthly",
    tone: "text-emerald-600 bg-emerald-500/12 dark:text-emerald-400",
  },
  {
    icon: Cpu,
    title: "Shared AI Key Quota",
    detail: "Backup Gemini / LLM tokens for a student's free daily AI allowance before adding their own key.",
    badge: "Usage-based",
    tone: "text-violet-600 bg-violet-500/12 dark:text-violet-400",
  },
];

const MILESTONES: SupportMilestone[] = [
  "",
  "Landed internship",
  "Landed full-time job",
  "Got interviews",
  "Saved hours",
];

const KIND_LABELS: Record<SupportKind, string> = {
  github_star: "Starred GitHub",
  shared: "Shared FindIntern",
  contributed: "Contributed",
  tip: "Gateway support",
};

const CHANNEL_LABELS: Record<string, string> = {
  github_sponsors: "GitHub Sponsors",
  razorpay: "Razorpay",
  buymeacoffee: "Buy Me a Coffee",
  stripe: "Stripe",
};

export function SupportBoard() {
  const [viewer, setViewer] = useState<User | null>(null);
  const [summary, setSummary] = useState<SupportSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  const [amountInput, setAmountInput] = useState<string>("299");
  const [purpose, setPurpose] = useState<SupportPurpose>("hosting");
  const [noteOpen, setNoteOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [removingId, setRemovingId] = useState<string | null>(null);

  const [kind, setKind] = useState<SupportKind>("github_star");
  const [channel, setChannel] = useState<SupportChannel>("");
  const [supporterName, setSupporterName] = useState("");
  const [milestone, setMilestone] = useState<SupportMilestone>("");
  const [note, setNote] = useState("");
  const [isPublic, setIsPublic] = useState(true);

  useEffect(() => {
    api<User>("/auth/me")
      .then((u) => {
        setViewer(u);
        return api<Profile>("/profile")
          .then((p) => {
            if (p.full_name) setSupporterName((prev) => prev || p.full_name);
          })
          .catch(() => undefined);
      })
      .catch(() => setViewer(null));
  }, []);

  const reloadSupport = useCallback(async () => {
    setError(null);
    try {
      setSummary(await api<SupportSummary>("/support"));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    api<SupportSummary>("/support")
      .then((data) => {
        if (!active) return;
        setSummary(data);
        setError(null);
      })
      .catch((err) => {
        if (active) setError(errorMessage(err));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const parsedAmount = (() => {
    const n = Number.parseInt(amountInput, 10);
    return Number.isFinite(n) && n > 0 && n <= 500_000 ? n : null;
  })();

  async function copyText(text: string, key: string, message: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedKey(key);
      setNotice(message);
      setTimeout(() => setCopiedKey((prev) => (prev === key ? null : prev)), 2000);
    } catch {
      setNotice("Could not access clipboard—copy it manually.");
    }
  }

  async function handleShare() {
    const shareUrl = typeof window !== "undefined" ? window.location.origin : "";
    const text = `Check out FindIntern — free open-source internship & job assistant with Truth-Guarded resumes and cold outreach: ${shareUrl}`;
    if (typeof navigator !== "undefined" && navigator.share) {
      try {
        await navigator.share({ title: "FindIntern", text, url: shareUrl });
        if (viewer?.verified) await quickLog("shared");
        return;
      } catch {
        // User cancelled or Web Share fell back to clipboard.
      }
    }
    await copyText(text, "share", "Copied invite message to clipboard.");
  }

  async function quickLog(nextKind: SupportKind, nextChannel: SupportChannel = "") {
    if (!viewer?.verified) {
      setNotice("Log in to record your milestone on the community wall.");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await api<SupportAction>("/support", {
        method: "POST",
        json: {
          // A one-click log never shows a name field, so it stays anonymous on the public wall.
          supporter_name: "",
          kind: nextKind,
          channel: nextChannel,
          purpose: nextKind === "tip" ? purpose : "general",
          amount_inr: nextKind === "tip" ? parsedAmount : null,
          milestone,
          note: "",
          is_public: true,
        },
      });
      setNotice("Thank you! Logged on the community wall.");
      await reloadSupport();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  function openNoteFor(nextKind: SupportKind, nextChannel: SupportChannel = "") {
    setKind(nextKind);
    setChannel(nextChannel);
    setNoteOpen(true);
    setNotice(null);
    setError(null);
  }

  async function submitNote(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      await api<SupportAction>("/support", {
        method: "POST",
        json: {
          supporter_name: supporterName,
          kind,
          channel: kind === "tip" ? channel : "",
          purpose: kind === "tip" ? purpose : "general",
          amount_inr: kind === "tip" ? parsedAmount : null,
          milestone,
          note,
          is_public: isPublic,
        },
      });
      setNoteOpen(false);
      setNote("");
      setNotice("Thank you! Your note is saved.");
      await reloadSupport();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  async function removeEntry(id: string) {
    setRemovingId(id);
    setError(null);
    try {
      await api(`/support/${id}`, { method: "DELETE" });
      setNotice("Removed your support entry.");
      await reloadSupport();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setRemovingId(null);
    }
  }

  const ch = summary?.channels;
  const gatewayLinks = [
    ch?.razorpay_url && {
      key: "razorpay" as SupportChannel,
      label: "Pay via Razorpay (UPI, Cards, Netbanking)",
      hint: "Processed securely by Razorpay without exposing personal UPI details",
      href: ch.razorpay_url,
      primary: true,
    },
    ch?.github_sponsors_url && {
      key: "github_sponsors" as SupportChannel,
      label: "GitHub Sponsors",
      hint: "Monthly or one-time open-source sponsorship",
      href: ch.github_sponsors_url,
      primary: false,
    },
    ch?.buymeacoffee_url && {
      key: "buymeacoffee" as SupportChannel,
      label: "Buy Me a Coffee",
      hint: "International cards & Apple/Google Pay",
      href: ch.buymeacoffee_url,
      primary: false,
    },
    ch?.stripe_url && {
      key: "stripe" as SupportChannel,
      label: "Stripe Checkout",
      hint: "Global cards (pay what you want)",
      href: ch.stripe_url,
      primary: false,
    },
  ].filter(Boolean) as {
    key: SupportChannel;
    label: string;
    hint: string;
    href: string;
    primary: boolean;
  }[];

  const myKinds = new Set(summary?.my_kinds ?? []);

  return (
    <div className="flex flex-col gap-6">
      {viewer && (
        <div>
          <Link
            href="/dashboard"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-label-2 hover:text-label"
          >
            <ArrowLeft className="size-3.5" /> Back to dashboard
          </Link>
        </div>
      )}

      {/* Pledge / counts header */}
      <GlassCard blur={5} tint={0.82} className="rounded-3xl p-6 sm:p-8">
        <div className="flex flex-wrap items-center justify-between gap-6">
          <div className="max-w-xl">
            <div className="inline-flex items-center gap-2 rounded-full bg-rose-500/12 px-3 py-1 text-xs font-semibold text-rose-600 dark:text-rose-300">
              <Heart className="size-3.5 fill-current" />
              <span>Zero paywalls · Supported voluntarily</span>
            </div>
            <h2 className="mt-3 text-xl font-bold tracking-tight text-label sm:text-2xl">
              {ch?.message ||
                "Only contribute if FindIntern helped you—every rupee goes toward domain, hosting & shared AI keys, and a GitHub star helps just as much."}
            </h2>
          </div>

          {summary && (
            <dl className="grid grid-cols-3 gap-4 sm:gap-6">
              <div>
                <dt className="text-xs text-label-2">Supporters</dt>
                <dd className="mt-0.5 text-2xl font-bold tabular-nums text-label">
                  {summary.counts.total_supporters}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-label-2">Stars logged</dt>
                <dd className="mt-0.5 text-2xl font-bold tabular-nums text-label">
                  {summary.counts.stars_logged}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-label-2">Infra tips</dt>
                <dd className="mt-0.5 text-2xl font-bold tabular-nums text-label">
                  {summary.counts.tips_logged}
                </dd>
              </div>
            </dl>
          )}
        </div>
      </GlassCard>

      {/* What running costs look like */}
      <div className="grid gap-4 md:grid-cols-3">
        {INFRA_COSTS.map((item) => (
          <div key={item.title} className="rounded-3xl border glass p-5">
            <div className="flex items-center justify-between gap-2">
              <span className={cx("flex size-9 items-center justify-center rounded-xl", item.tone)}>
                <item.icon className="size-4.5" />
              </span>
              <Badge tone="neutral">{item.badge}</Badge>
            </div>
            <h3 className="mt-3.5 text-sm font-semibold text-label">{item.title}</h3>
            <p className="mt-1 text-xs leading-relaxed text-label-2">{item.detail}</p>
          </div>
        ))}
      </div>

      {error && <Alert tone="error">{error}</Alert>}
      {notice && <Alert tone="success">{notice}</Alert>}

      {/* Two main paths: Free support + Payment Gateway Checkout */}
      <div className="grid gap-6 lg:grid-cols-2">
        {/* Free ways to support */}
        <section className="flex flex-col justify-between rounded-3xl border glass p-6 sm:p-7">
          <div>
            <div className="flex items-center gap-2">
              <span className="flex size-9 items-center justify-center rounded-xl bg-amber-500/15 text-amber-500">
                <Star className="size-4.5 fill-current" />
              </span>
              <div>
                <h3 className="text-lg font-semibold text-label">Support without paying a rupee</h3>
                <p className="text-xs text-label-2">Free actions that help other students discover FindIntern</p>
              </div>
            </div>

            <div className="mt-5 flex flex-col gap-3">
              {/* GitHub Star */}
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border glass p-4">
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-semibold text-label">Star the GitHub repository</p>
                  <p className="mt-0.5 text-xs text-label-2">
                    Helps open-source contributors and fellow students trust the project.
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <a href={REPO_URL} target="_blank" rel="noreferrer">
                    <Button size="sm" variant="secondary" icon={<Star className="size-3.5 text-amber-500" />}>
                      Star repo
                    </Button>
                  </a>
                  {viewer?.verified && (
                    <Button
                      size="sm"
                      variant={myKinds.has("github_star") ? "outline" : "ghost"}
                      loading={saving}
                      onClick={() => openNoteFor("github_star")}
                    >
                      {myKinds.has("github_star") ? "Starred ✓" : "I starred it"}
                    </Button>
                  )}
                </div>
              </div>

              {/* Leave a review */}
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border glass p-4">
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-semibold text-label">Leave an honest review</p>
                  <p className="mt-0.5 text-xs text-label-2">
                    Rate what helped (matching, tailoring, outreach) so peers know what works.
                  </p>
                </div>
                <Link href="/reviews">
                  <Button size="sm" variant="secondary" icon={<MessageSquareHeart className="size-3.5" />}>
                    Rate FindIntern
                  </Button>
                </Link>
              </div>

              {/* Share with peers */}
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border glass p-4">
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-semibold text-label">Share with your college or batch</p>
                  <p className="mt-0.5 text-xs text-label-2">
                    Send FindIntern to friends prepping for internships or placements.
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <Button
                    size="sm"
                    variant="secondary"
                    icon={copiedKey === "share" ? <Check className="size-3.5 text-emerald-500" /> : <Share2 className="size-3.5" />}
                    onClick={handleShare}
                  >
                    {copiedKey === "share" ? "Copied" : "Share link"}
                  </Button>
                  {viewer?.verified && (
                    <Button
                      size="sm"
                      variant={myKinds.has("shared") ? "outline" : "ghost"}
                      onClick={() => openNoteFor("shared")}
                    >
                      {myKinds.has("shared") ? "Shared ✓" : "Mark shared"}
                    </Button>
                  )}
                </div>
              </div>

              {/* Suggest boards / contribute */}
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border glass p-4">
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-semibold text-label">Contribute or suggest a company board</p>
                  <p className="mt-0.5 text-xs text-label-2">
                    Every company board or bug report makes listings fresher for everyone.
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <Link href={viewer ? "/sources" : `${REPO_URL}/issues`} target={viewer ? undefined : "_blank"}>
                    <Button size="sm" variant="secondary" icon={<GitPullRequest className="size-3.5" />}>
                      {viewer ? "Suggest board" : "GitHub issues"}
                    </Button>
                  </Link>
                  {viewer?.verified && (
                    <Button size="sm" variant="ghost" onClick={() => openNoteFor("contributed")}>
                      {myKinds.has("contributed") ? "Logged ✓" : "Log PR/tip"}
                    </Button>
                  )}
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Payment Gateway Checkout */}
        <section className="flex flex-col justify-between rounded-3xl border glass p-6 sm:p-7">
          <div>
            <div className="flex items-center gap-2">
              <span className="flex size-9 items-center justify-center rounded-xl bg-emerald-500/15 text-emerald-600 dark:text-emerald-400">
                <Server className="size-4.5" />
              </span>
              <div>
                <h3 className="text-lg font-semibold text-label">Fund domain, hosting &amp; AI keys</h3>
                <p className="text-xs text-label-2">
                  Processed via payment gateways—personal UPI IDs and bank details stay private.
                </p>
              </div>
            </div>

            {loading ? (
              <Skeleton className="mt-5 h-60 rounded-2xl" />
            ) : gatewayLinks.length > 0 ? (
              <div className="mt-5 flex flex-col gap-5">
                {/* Suggested amounts */}
                <div>
                  <span className="pl-1 text-[13px] font-medium text-label-2">
                    Suggested contribution (INR)
                  </span>
                  <div className="mt-2 flex flex-wrap gap-2">
                    {PRESET_AMOUNTS.map((p) => {
                      const active = parsedAmount === p.amount;
                      return (
                        <button
                          key={p.amount}
                          type="button"
                          onClick={() => {
                            setAmountInput(String(p.amount));
                            setPurpose(p.purpose);
                          }}
                          className={cx(
                            "pressable rounded-2xl border px-4 py-2 text-left transition-colors",
                            active
                              ? "border-tint bg-tint/15 text-tint"
                              : "border-separator bg-fill text-label hover:bg-fill-strong",
                          )}
                        >
                          <div className="text-sm font-bold tabular-nums">{p.label}</div>
                          <div className="text-[11px] opacity-80">{p.hint}</div>
                        </button>
                      );
                    })}
                    <div className="min-w-28 flex-1">
                      <input
                        type="number"
                        min={1}
                        max={500000}
                        aria-label="Custom amount in INR"
                        placeholder="Custom ₹"
                        value={amountInput}
                        onChange={(e) => setAmountInput(e.target.value)}
                        className="field h-full w-full rounded-2xl border px-3.5 py-2 text-sm tabular-nums outline-none"
                      />
                    </div>
                  </div>
                </div>

                {/* Purpose allocation */}
                <div>
                  <span className="pl-1 text-[13px] font-medium text-label-2">Put this toward</span>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {PURPOSES.map((p) => (
                      <button
                        key={p.value}
                        type="button"
                        onClick={() => setPurpose(p.value)}
                        className={cx(
                          "pressable rounded-full px-3 py-1.5 text-xs font-medium",
                          purpose === p.value
                            ? "bg-tint text-white"
                            : "bg-fill text-label-2 hover:bg-fill-strong hover:text-label",
                        )}
                      >
                        {p.label}
                      </button>
                    ))}
                  </div>
                </div>

                {/* Gateway checkout links */}
                <div className="flex flex-col gap-2.5">
                  {gatewayLinks.map((link) => (
                    <div
                      key={link.key}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border glass p-4"
                    >
                      <div className="min-w-0 flex-1">
                        <p className="text-sm font-semibold text-label">{link.label}</p>
                        <p className="mt-0.5 text-xs text-label-2">{link.hint}</p>
                      </div>
                      <div className="flex items-center gap-2">
                        {link.primary ? (
                          <GlassButton
                            asChild
                            material="tinted"
                            size="sm"
                            icon={<ExternalLink />}
                            className="rounded-full bg-tint font-semibold text-white"
                          >
                            <a href={link.href} target="_blank" rel="noreferrer">
                              Continue
                            </a>
                          </GlassButton>
                        ) : (
                          <a href={link.href} target="_blank" rel="noreferrer">
                            <Button size="sm" variant="secondary" icon={<ExternalLink className="size-3.5" />}>
                              Open
                            </Button>
                          </a>
                        )}
                        {viewer?.verified && (
                          <Button size="sm" variant="ghost" onClick={() => openNoteFor("tip", link.key)}>
                            Log note
                          </Button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>

                <p className="flex items-center gap-1.5 text-xs text-label-3">
                  <ShieldCheck className="size-3.5 shrink-0 text-emerald-500" />
                  <span>
                    Payments go directly through the gateway—your personal UPI ID or card stays masked.
                  </span>
                </p>
              </div>
            ) : (
              <div className="mt-5 flex flex-col gap-4 rounded-2xl border glass p-5">
                <p className="text-sm leading-relaxed text-label-2">
                  No payment gateway link is configured on this instance yet. You can still support FindIntern cleanly by starring the repository, leaving a review, or bringing your own free Gemini API key in Settings so you don&apos;t use shared server quota.
                </p>
                <div className="flex flex-wrap gap-2">
                  <GlassButton
                    asChild
                    material="tinted"
                    size="sm"
                    icon={<Star />}
                    className="rounded-full bg-tint font-semibold text-white"
                  >
                    <a href={REPO_URL} target="_blank" rel="noreferrer">
                      Star on GitHub
                    </a>
                  </GlassButton>
                  <Link href="/reviews">
                    <Button size="sm" variant="secondary">
                      Write a review
                    </Button>
                  </Link>
                </div>
                <p className="border-t border-separator pt-3 text-xs text-label-3">
                  Self-hosting? Add <code className="font-mono">SUPPORT_GITHUB_SPONSORS_URL</code>,{" "}
                  <code className="font-mono">SUPPORT_RAZORPAY_URL</code>,{" "}
                  <code className="font-mono">SUPPORT_BUYMEACOFFEE_URL</code>, or{" "}
                  <code className="font-mono">SUPPORT_STRIPE_URL</code> in <code className="font-mono">.env</code> (keeps your personal UPI ID hidden behind a gateway).
                </p>
              </div>
            )}
          </div>
        </section>
      </div>

      {/* Thank-you & milestone composer */}
      {noteOpen && viewer?.verified && (
        <form
          onSubmit={submitNote}
          className="animate-sheet rounded-3xl border glass-thick p-6 sm:p-7"
        >
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-separator pb-4">
            <div>
              <h3 className="text-lg font-semibold text-label">
                {kind === "tip" ? "Log a gateway contribution & thank-you note" : `Log: ${KIND_LABELS[kind]}`}
              </h3>
              <p className="text-xs text-label-2">
                {kind === "tip"
                  ? "Optional thank-you note for the supporter wall (no card or payment details stored)."
                  : "Celebrate a milestone or share why FindIntern helped you."}
              </p>
            </div>
            <Button type="button" variant="ghost" size="sm" onClick={() => setNoteOpen(false)}>
              Close
            </Button>
          </div>

          <div className="mt-5 grid gap-4 sm:grid-cols-2">
            <Input
              label="Your name"
              maxLength={80}
              placeholder="Asha Verma"
              value={supporterName}
              onChange={(e) => setSupporterName(e.target.value)}
            />
            {kind === "tip" && (
              <Input
                label="Amount (INR, optional)"
                type="number"
                min={1}
                max={500000}
                value={amountInput}
                onChange={(e) => setAmountInput(e.target.value)}
              />
            )}
          </div>

          <div className="mt-4">
            {kind === "tip" && (
              <div className="mb-4">
                <span className="pl-1 text-[13px] font-medium text-label-2">Toward</span>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {PURPOSES.map((p) => (
                    <button
                      key={p.value}
                      type="button"
                      onClick={() => setPurpose(p.value)}
                      className={cx(
                        "pressable rounded-full px-3 py-1.5 text-xs font-medium",
                        purpose === p.value
                          ? "bg-tint text-white"
                          : "bg-fill text-label-2 hover:bg-fill-strong hover:text-label",
                      )}
                    >
                      {p.label}
                    </button>
                  ))}
                </div>
              </div>
            )}
            <span className="pl-1 text-[13px] font-medium text-label-2">Milestone (optional)</span>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {MILESTONES.filter(Boolean).map((m) => (
                <button
                  key={m}
                  type="button"
                  onClick={() => setMilestone(milestone === m ? "" : m)}
                  className={cx(
                    "pressable rounded-full px-3 py-1.5 text-xs font-medium",
                    milestone === m
                      ? "bg-emerald-600 text-white dark:bg-emerald-500 dark:text-zinc-950"
                      : "bg-fill text-label-2 hover:bg-fill-strong hover:text-label",
                  )}
                >
                  {m}
                </button>
              ))}
            </div>
          </div>

          <div className="mt-4 flex flex-col gap-4">
            <Textarea
              label="Thank-you note (optional)"
              rows={3}
              maxLength={280}
              placeholder="e.g. Got my first backend internship reply using tailored cold outreach!"
              value={note}
              onChange={(e) => setNote(e.target.value)}
            />
            <Toggle
              label="Show on the public supporter wall"
              hint="Turn off to count your support privately."
              checked={isPublic}
              onChange={setIsPublic}
            />
          </div>

          <div className="mt-5 flex justify-end gap-2">
            <Button type="button" variant="ghost" onClick={() => setNoteOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={saving} icon={<Check className="size-4" />}>
              Save support note
            </Button>
          </div>
        </form>
      )}

      {/* Supporter Wall */}
      <section className="flex flex-col gap-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-lg font-semibold text-label">Community supporter wall</h3>
            <p className="text-xs text-label-2">
              Real stars, shares, milestones, and voluntary thank-you notes from verified accounts.
            </p>
          </div>
          {viewer?.verified ? (
            <Button
              size="sm"
              variant="secondary"
              icon={<Sparkles className="size-3.5 text-tint" />}
              onClick={() => openNoteFor("github_star")}
            >
              Add a milestone / note
            </Button>
          ) : (
            <Link href="/login?next=/support">
              <Button size="sm" variant="secondary">
                Log in to add yours
              </Button>
            </Link>
          )}
        </div>

        {loading ? (
          <div className="grid gap-4 md:grid-cols-3">
            {[0, 1, 2].map((i) => (
              <Skeleton key={i} className="h-32 rounded-3xl" />
            ))}
          </div>
        ) : summary && summary.wall.length > 0 ? (
          <div className="stagger grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {summary.wall.map((item) => (
              <article
                key={item.id}
                className="flex flex-col justify-between rounded-3xl border glass p-5"
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="text-sm font-semibold text-label">{item.supporter_name}</p>
                      <p className="text-xs text-label-3">{timeAgo(item.created_at)}</p>
                    </div>
                    {item.is_mine && (
                      <button
                        type="button"
                        aria-label="Remove entry"
                        disabled={removingId === item.id}
                        onClick={() => removeEntry(item.id)}
                        className="rounded-lg p-1 text-label-3 hover:bg-fill hover:text-red-500"
                      >
                        <Trash2 className="size-3.5" />
                      </button>
                    )}
                  </div>

                  <div className="mt-3 flex flex-wrap gap-1.5">
                    <Badge tone={item.kind === "tip" ? "success" : "brand"}>
                      {KIND_LABELS[item.kind]}
                      {item.amount_inr ? ` · ₹${item.amount_inr}` : ""}
                    </Badge>
                    {item.kind === "tip" &&
                      item.purpose &&
                      item.purpose !== "general" &&
                      PURPOSE_LABELS[item.purpose] && (
                        <Badge tone="neutral">For: {PURPOSE_LABELS[item.purpose]}</Badge>
                      )}
                    {item.channel && CHANNEL_LABELS[item.channel] && (
                      <Badge tone="neutral">{CHANNEL_LABELS[item.channel]}</Badge>
                    )}
                    {item.milestone && <Badge tone="success">{item.milestone}</Badge>}
                  </div>

                  {item.note && (
                    <p className="mt-3 text-sm leading-relaxed text-label-2">{item.note}</p>
                  )}
                </div>
              </article>
            ))}
          </div>
        ) : (
          <div className="rounded-3xl border glass px-6 py-10 text-center">
            <p className="text-sm font-semibold text-label">No public support notes yet</p>
            <p className="mt-1 text-xs text-label-2">
              Star the repo, share FindIntern with a friend, or celebrate an internship offer here.
            </p>
          </div>
        )}
      </section>
    </div>
  );
}
