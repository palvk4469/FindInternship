"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import {
  ArrowLeft,
  Check,
  Edit3,
  MessageSquarePlus,
  Star,
  ThumbsDown,
  ThumbsUp,
  Trash2,
} from "lucide-react";

import { HappyAsk } from "@/components/features/happy-ask";
import { GlassButton, GlassCard, GlassTabs } from "@/components/liquid-glass";
import { Alert, Badge, Button, Input, Skeleton, Textarea, cx } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { timeAgo } from "@/lib/format";
import type {
  PlatformReview,
  Profile,
  ReviewFeatureArea,
  ReviewOutcomeTag,
  ReviewSummary,
  User,
} from "@/lib/types";

const FEATURE_OPTIONS: { value: "" | ReviewFeatureArea; label: string }[] = [
  { value: "", label: "All areas" },
  { value: "overall", label: "Overall" },
  { value: "matching", label: "Matching" },
  { value: "tailoring", label: "Resume tailoring" },
  { value: "outreach", label: "Cold outreach" },
  { value: "applying", label: "Applying" },
  { value: "prep", label: "Interview prep" },
];

const FEATURE_LABELS: Record<string, string> = Object.fromEntries(
  FEATURE_OPTIONS.filter((o) => o.value).map((o) => [o.value, o.label]),
);

const OUTCOME_OPTIONS: ReviewOutcomeTag[] = [
  "",
  "Got replies",
  "Landed interview",
  "Landed offer",
  "Saved hours",
  "Still looking",
];

const SORT_TABS = [
  { value: "helpful", label: "Most helpful" },
  { value: "recent", label: "Newest" },
  { value: "top", label: "Top rated" },
];

export function StarRow({ rating, size = "sm" }: { rating: number; size?: "sm" | "md" }) {
  const dim = size === "md" ? "size-4.5" : "size-3.5";
  return (
    <div className="inline-flex items-center gap-0.5" aria-label={`${rating} out of 5 stars`}>
      {[1, 2, 3, 4, 5].map((n) => (
        <Star
          key={n}
          className={cx(
            dim,
            n <= rating
              ? "fill-amber-400 text-amber-400"
              : "text-zinc-300 dark:text-zinc-600",
          )}
        />
      ))}
    </div>
  );
}

function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "?";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

export function ReviewCard({
  review,
  onToggleHelpful,
  votingId,
}: {
  review: PlatformReview;
  onToggleHelpful?: (reviewId: string) => void;
  votingId?: string | null;
}) {
  return (
    <article className="flex h-full flex-col justify-between rounded-3xl border glass glass-interactive p-5">
      <div>
        <div className="flex items-start justify-between gap-3">
          <div className="flex min-w-0 items-center gap-3">
            <span className="flex size-9 shrink-0 items-center justify-center rounded-full bg-tint/15 text-xs font-bold text-tint">
              {initials(review.author_name)}
            </span>
            <div className="min-w-0">
              <div className="flex items-center gap-1.5">
                <p className="truncate text-sm font-semibold text-label">{review.author_name}</p>
                {review.is_mine && <Badge tone="brand">You</Badge>}
              </div>
              <p className="truncate text-xs text-label-2">
                {review.author_role ? `${review.author_role} · ` : ""}
                {timeAgo(review.updated_at)}
              </p>
            </div>
          </div>

          <StarRow rating={review.rating} />
        </div>

        <div className="mt-3.5 flex flex-wrap items-center gap-1.5">
          <Badge tone={review.helpful ? "success" : "warning"}>
            {review.helpful ? (
              <span className="inline-flex items-center gap-1">
                <ThumbsUp className="size-3" /> Helpful
              </span>
            ) : (
              <span className="inline-flex items-center gap-1">
                <ThumbsDown className="size-3" /> Needs work
              </span>
            )}
          </Badge>
          <Badge tone="neutral">{FEATURE_LABELS[review.feature_area] ?? review.feature_area}</Badge>
          {review.outcome_tag && <Badge tone="brand">{review.outcome_tag}</Badge>}
        </div>

        {review.title && (
          <h3 className="mt-3 text-[15px] font-semibold leading-snug text-label">{review.title}</h3>
        )}
        <p className="mt-1.5 whitespace-pre-line text-sm leading-relaxed text-label-2">
          {review.comment}
        </p>
      </div>

      {onToggleHelpful && (
        <div className="mt-4 flex items-center justify-between border-t border-separator pt-3">
          {review.is_mine ? (
            <span className="text-xs text-label-3">
              {review.helpful_votes > 0
                ? `${review.helpful_votes} found this helpful`
                : "Your review"}
            </span>
          ) : (
            <button
              type="button"
              disabled={votingId === review.id}
              onClick={() => onToggleHelpful(review.id)}
              className={cx(
                "pressable inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium transition-colors",
                review.viewer_voted
                  ? "bg-tint/15 text-tint"
                  : "bg-fill text-label-2 hover:bg-fill-strong hover:text-label",
              )}
            >
              <ThumbsUp className={cx("size-3.5", review.viewer_voted && "fill-current")} />
              <span>Helpful</span>
              {review.helpful_votes > 0 && (
                <span className="tabular-nums">({review.helpful_votes})</span>
              )}
            </button>
          )}
        </div>
      )}
    </article>
  );
}

const PAGE_SIZE = 24;

export function ReviewsBoard({ showDashboardBack = true }: { showDashboardBack?: boolean }) {
  const [viewer, setViewer] = useState<User | null>(null);
  const [summary, setSummary] = useState<ReviewSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [featureFilter, setFeatureFilter] = useState<"" | ReviewFeatureArea>("");
  const [ratingFilter, setRatingFilter] = useState<number | null>(null);
  const [helpfulOnly, setHelpfulOnly] = useState(false);
  const [sort, setSort] = useState("helpful");

  const [composerOpen, setComposerOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [votingId, setVotingId] = useState<string | null>(null);
  const [loadingMore, setLoadingMore] = useState(false);

  const [authorName, setAuthorName] = useState("");
  const [authorRole, setAuthorRole] = useState("");
  const [rating, setRating] = useState(5);
  const [hoverRating, setHoverRating] = useState<number | null>(null);
  const [helpful, setHelpful] = useState(true);
  const [featureArea, setFeatureArea] = useState<ReviewFeatureArea>("overall");
  const [outcomeTag, setOutcomeTag] = useState<ReviewOutcomeTag>("");
  const [title, setTitle] = useState("");
  const [comment, setComment] = useState("");

  useEffect(() => {
    api<User>("/auth/me")
      .then((u) => {
        setViewer(u);
        return api<Profile>("/profile")
          .then((p) => {
            if (p.full_name) {
              setAuthorName((prev) => prev || p.full_name);
            }
          })
          .catch(() => undefined);
      })
      .catch(() => setViewer(null));
  }, []);

  const fetchReviews = useCallback(async (page = 1) => {
    const query: Record<string, string> = { sort, page_size: String(PAGE_SIZE), page: String(page) };
    if (featureFilter) query.feature_area = featureFilter;
    if (ratingFilter !== null) query.rating = String(ratingFilter);
    if (helpfulOnly) query.helpful_only = "true";
    return api<ReviewSummary>("/reviews", { query });
  }, [featureFilter, ratingFilter, helpfulOnly, sort]);

  const reloadReviews = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setSummary(await fetchReviews());
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [fetchReviews]);

  useEffect(() => {
    let active = true;
    fetchReviews()
      .then((data) => {
        if (!active) return;
        setError(null);
        setSummary(data);
      })
      .catch((err) => {
        if (!active) return;
        setError(errorMessage(err));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [fetchReviews]);

  /** Appends the next page; reviews already shown are skipped if the order shifted. */
  async function loadMore() {
    if (!summary) return;
    setLoadingMore(true);
    try {
      const next = await fetchReviews(summary.page + 1);
      setSummary((s) => {
        if (!s) return next;
        const seen = new Set(s.items.map((r) => r.id));
        return { ...next, items: [...s.items, ...next.items.filter((r) => !seen.has(r.id))] };
      });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoadingMore(false);
    }
  }

  function openComposer() {
    setNotice(null);
    setError(null);
    if (summary?.mine) {
      setAuthorName(summary.mine.author_name);
      setAuthorRole(summary.mine.author_role);
      setRating(summary.mine.rating);
      setHelpful(summary.mine.helpful);
      setFeatureArea(summary.mine.feature_area);
      setOutcomeTag(summary.mine.outcome_tag);
      setTitle(summary.mine.title);
      setComment(summary.mine.comment);
    }
    setComposerOpen(true);
  }

  async function submitReview(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      await api<PlatformReview>("/reviews/mine", {
        method: "PUT",
        json: {
          author_name: authorName,
          author_role: authorRole,
          rating,
          helpful,
          feature_area: featureArea,
          outcome_tag: outcomeTag,
          title,
          comment,
        },
      });
      setComposerOpen(false);
      setNotice(summary?.mine ? "Your review has been updated." : "Thanks! Your review is live.");
      await reloadReviews();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  async function deleteReview() {
    setDeleting(true);
    setError(null);
    setNotice(null);
    try {
      await api("/reviews/mine", { method: "DELETE" });
      setComposerOpen(false);
      setTitle("");
      setComment("");
      setOutcomeTag("");
      setNotice("Your review has been removed.");
      await reloadReviews();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setDeleting(false);
    }
  }

  async function handleHelpfulVote(reviewId: string) {
    if (!viewer) {
      setNotice("Sign in to mark reviews as helpful.");
      return;
    }
    setVotingId(reviewId);
    setError(null);
    try {
      const res = await api<{ helpful_votes: number; viewer_voted: boolean }>(
        `/reviews/${reviewId}/helpful`,
        { method: "POST" },
      );
      setSummary((prev) =>
        prev
          ? {
              ...prev,
              items: prev.items.map((item) =>
                item.id === reviewId
                  ? { ...item, helpful_votes: res.helpful_votes, viewer_voted: res.viewer_voted }
                  : item,
              ),
            }
          : prev,
      );
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setVotingId(null);
    }
  }

  const total = summary?.total ?? 0;
  const activeStars = hoverRating ?? rating;

  return (
    <div className="flex flex-col gap-6">
      {showDashboardBack && viewer && (
        <div>
          <Link
            href="/dashboard"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-label-2 hover:text-label"
          >
            <ArrowLeft className="size-3.5" /> Back to dashboard
          </Link>
        </div>
      )}

      {/* Overview & Summary */}
      <GlassCard blur={5} tint={0.82} className="rounded-3xl p-6 sm:p-8">
        <div className="grid items-center gap-8 lg:grid-cols-[auto_1fr_auto]">
          <div className="flex flex-col items-start gap-2">
            <div className="flex items-baseline gap-2">
              {total > 0 ? (
                <>
                  <span className="text-4xl font-bold tracking-tight tabular-nums text-label sm:text-5xl">
                    {summary!.average_rating.toFixed(1)}
                  </span>
                  <span className="text-sm font-medium text-label-2">/ 5.0</span>
                </>
              ) : (
                <span className="text-2xl font-bold tracking-tight text-label">No ratings yet</span>
              )}
            </div>
            <StarRow rating={total > 0 ? Math.round(summary!.average_rating) : 0} size="md" />
            <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-label-2">
              <span className="tabular-nums font-medium">
                {total} {total === 1 ? "review" : "reviews"}
              </span>
              {total > 0 && (
                <Badge tone="success">
                  {summary!.helpful_percent}% found it helpful
                </Badge>
              )}
            </div>
          </div>

          <div className="flex flex-col gap-1.5">
            {[5, 4, 3, 2, 1].map((stars) => {
              const count = summary?.counts_by_rating[String(stars)] ?? 0;
              const pct = total > 0 ? Math.round((count / total) * 100) : 0;
              const selected = ratingFilter === stars;
              return (
                <button
                  key={stars}
                  type="button"
                  onClick={() => setRatingFilter(selected ? null : stars)}
                  className={cx(
                    "group flex items-center gap-3 rounded-lg px-2 py-0.5 text-left text-xs transition-colors",
                    selected ? "bg-tint/15 text-tint" : "hover:bg-fill",
                  )}
                >
                  <span className="w-8 shrink-0 font-medium tabular-nums text-label-2">
                    {stars}★
                  </span>
                  <div className="h-2 flex-1 overflow-hidden rounded-full bg-fill-strong">
                    <div
                      className="h-full rounded-full bg-amber-400 transition-all duration-500"
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                  <span className="w-8 shrink-0 text-right tabular-nums text-label-3">
                    {count}
                  </span>
                </button>
              );
            })}
          </div>

          <div className="flex flex-col items-start gap-2 lg:items-end">
            {viewer ? (
              viewer.verified ? (
                <GlassButton
                  material="tinted"
                  size="md"
                  icon={summary?.mine ? <Edit3 /> : <MessageSquarePlus />}
                  className="rounded-full bg-tint font-semibold text-white"
                  onClick={() => (composerOpen ? setComposerOpen(false) : openComposer())}
                >
                  {composerOpen
                    ? "Close editor"
                    : summary?.mine
                      ? "Edit your review"
                      : "Write a review"}
                </GlassButton>
              ) : (
                <Link href="/verify">
                  <Button size="md">Verify email to review</Button>
                </Link>
              )
            ) : (
              <GlassButton
                asChild
                material="tinted"
                size="md"
                icon={<MessageSquarePlus />}
                className="rounded-full bg-tint font-semibold text-white"
              >
                <Link href="/login?next=/reviews">Log in to leave a review</Link>
              </GlassButton>
            )}
            <p className="text-xs text-label-3">
              One verified review per student · Editable anytime
            </p>
          </div>
        </div>
      </GlassCard>

      {error && <Alert tone="error">{error}</Alert>}
      {notice && <Alert tone="success">{notice}</Alert>}
      {summary?.mine?.outcome_tag === "Landed offer" ? (
        <HappyAsk moment="offer" />
      ) : summary?.mine?.rating === 5 ? (
        <HappyAsk moment="five_star" />
      ) : null}

      {/* Review Composer */}
      {composerOpen && viewer?.verified && (
        <form
          onSubmit={submitReview}
          className="animate-sheet rounded-3xl border glass-thick p-6 sm:p-7"
        >
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-separator pb-4">
            <div>
              <h2 className="text-lg font-semibold text-label">
                {summary?.mine ? "Update your review" : "Share your honest experience"}
              </h2>
              <p className="text-xs text-label-2">
                Your feedback helps other students decide and shapes what we build next.
              </p>
            </div>
            {summary?.mine && (
              <Button
                type="button"
                variant="danger"
                size="sm"
                loading={deleting}
                icon={<Trash2 className="size-3.5" />}
                onClick={deleteReview}
              >
                Delete review
              </Button>
            )}
          </div>

          <div className="mt-5 grid gap-5 sm:grid-cols-2">
            {/* Star rating */}
            <div>
              <span className="pl-1 text-[13px] font-medium text-label-2">Rating</span>
              <div className="mt-1.5 flex items-center gap-1.5">
                {[1, 2, 3, 4, 5].map((n) => (
                  <button
                    key={n}
                    type="button"
                    aria-label={`Rate ${n} star${n > 1 ? "s" : ""}`}
                    onMouseEnter={() => setHoverRating(n)}
                    onMouseLeave={() => setHoverRating(null)}
                    onClick={() => setRating(n)}
                    className="pressable rounded-xl p-1.5 hover:bg-fill"
                  >
                    <Star
                      className={cx(
                        "size-7 transition-colors",
                        n <= activeStars
                          ? "fill-amber-400 text-amber-400"
                          : "text-zinc-300 dark:text-zinc-600",
                      )}
                    />
                  </button>
                ))}
                <span className="ml-2 text-sm font-medium text-label-2 tabular-nums">
                  {activeStars}/5
                </span>
              </div>
            </div>

            {/* Helpful toggle */}
            <div>
              <span className="pl-1 text-[13px] font-medium text-label-2">
                Was FindIntern helpful for your search?
              </span>
              <div className="mt-2 flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => setHelpful(true)}
                  className={cx(
                    "pressable inline-flex items-center gap-1.5 rounded-full border px-4 py-2 text-xs font-semibold",
                    helpful
                      ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-700 dark:text-emerald-300"
                      : "border-separator bg-fill text-label-2 hover:text-label",
                  )}
                >
                  <ThumbsUp className="size-3.5" />
                  <span>Yes, it helped</span>
                </button>
                <button
                  type="button"
                  onClick={() => setHelpful(false)}
                  className={cx(
                    "pressable inline-flex items-center gap-1.5 rounded-full border px-4 py-2 text-xs font-semibold",
                    !helpful
                      ? "border-amber-500/40 bg-amber-500/15 text-amber-700 dark:text-amber-300"
                      : "border-separator bg-fill text-label-2 hover:text-label",
                  )}
                >
                  <ThumbsDown className="size-3.5" />
                  <span>Needs work</span>
                </button>
              </div>
            </div>

            <Input
              label="Your display name"
              required
              maxLength={80}
              placeholder="Asha Verma"
              value={authorName}
              onChange={(e) => setAuthorName(e.target.value)}
            />
            <Input
              label="College, degree, or target role (optional)"
              maxLength={100}
              placeholder="B.Tech CS · 2026 · Backend Intern"
              value={authorRole}
              onChange={(e) => setAuthorRole(e.target.value)}
            />
          </div>

          <div className="mt-5 grid gap-5 sm:grid-cols-2">
            <div>
              <span className="pl-1 text-[13px] font-medium text-label-2">
                Which part helped most?
              </span>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {FEATURE_OPTIONS.filter((o) => o.value).map((opt) => (
                  <button
                    key={opt.value}
                    type="button"
                    onClick={() => setFeatureArea(opt.value as ReviewFeatureArea)}
                    className={cx(
                      "pressable rounded-full px-3 py-1.5 text-xs font-medium",
                      featureArea === opt.value
                        ? "bg-tint text-white"
                        : "bg-fill text-label-2 hover:bg-fill-strong hover:text-label",
                    )}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <span className="pl-1 text-[13px] font-medium text-label-2">
                Outcome so far (optional)
              </span>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {OUTCOME_OPTIONS.filter(Boolean).map((tag) => (
                  <button
                    key={tag}
                    type="button"
                    onClick={() => setOutcomeTag(outcomeTag === tag ? "" : tag)}
                    className={cx(
                      "pressable rounded-full px-3 py-1.5 text-xs font-medium",
                      outcomeTag === tag
                        ? "bg-emerald-600 text-white dark:bg-emerald-500 dark:text-zinc-950"
                        : "bg-fill text-label-2 hover:bg-fill-strong hover:text-label",
                    )}
                  >
                    {tag}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <div className="mt-5 flex flex-col gap-4">
            <Input
              label="Headline (optional)"
              maxLength={120}
              placeholder="e.g. Tailored resume + cold outreach got me two startup calls"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
            />
            <Textarea
              label="Your review"
              required
              rows={4}
              maxLength={1000}
              placeholder="What worked well, what felt slow, or what helped you land interviews?"
              hint={`${comment.trim().length}/1000 characters (minimum 10)`}
              value={comment}
              onChange={(e) => setComment(e.target.value)}
            />
          </div>

          <div className="mt-5 flex flex-wrap items-center justify-end gap-2">
            <Button type="button" variant="ghost" onClick={() => setComposerOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={saving} icon={<Check className="size-4" />}>
              {summary?.mine ? "Save changes" : "Publish review"}
            </Button>
          </div>
        </form>
      )}

      {/* Filter & Sort Controls */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-1.5">
          {FEATURE_OPTIONS.map((opt) => (
            <button
              key={opt.value || "all"}
              type="button"
              onClick={() => setFeatureFilter(opt.value)}
              className={cx(
                "pressable rounded-full px-3.5 py-1.5 text-xs font-medium",
                featureFilter === opt.value
                  ? "bg-fill-strong text-label"
                  : "text-label-2 hover:bg-fill hover:text-label",
              )}
            >
              {opt.label}
            </button>
          ))}
          <button
            type="button"
            onClick={() => setHelpfulOnly((v) => !v)}
            className={cx(
              "pressable inline-flex items-center gap-1 rounded-full px-3.5 py-1.5 text-xs font-medium",
              helpfulOnly
                ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300"
                : "text-label-2 hover:bg-fill hover:text-label",
            )}
          >
            <ThumbsUp className="size-3" /> Helpful only
          </button>
          {ratingFilter !== null && (
            <button
              type="button"
              onClick={() => setRatingFilter(null)}
              className="pressable rounded-full bg-amber-500/15 px-3 py-1.5 text-xs font-medium text-amber-700 dark:text-amber-300"
            >
              {ratingFilter}★ ×
            </button>
          )}
        </div>

        <GlassTabs
          aria-label="Sort reviews"
          size="sm"
          options={SORT_TABS}
          value={sort}
          onValueChange={setSort}
        />
      </div>

      {/* Reviews Grid */}
      {loading ? (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {[0, 1, 2].map((i) => (
            <Skeleton key={i} className="h-52 rounded-3xl" />
          ))}
        </div>
      ) : summary && summary.items.length > 0 ? (
        <div className="stagger grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {summary.items.map((review) => (
            <ReviewCard
              key={review.id}
              review={review}
              onToggleHelpful={handleHelpfulVote}
              votingId={votingId}
            />
          ))}
          {summary.items.length < summary.matching && (
            <div className="flex justify-center md:col-span-2 lg:col-span-3">
              <Button variant="secondary" size="sm" loading={loadingMore} onClick={loadMore}>
                Show more ({(summary.matching - summary.items.length).toLocaleString("en-IN")} left)
              </Button>
            </div>
          )}
        </div>
      ) : (
        <div className="rounded-3xl border glass px-6 py-14 text-center">
          <p className="text-base font-semibold text-label">
            {total === 0 ? "No reviews yet" : "No reviews match those filters"}
          </p>
          <p className="mx-auto mt-1.5 max-w-md text-sm text-label-2">
            {total === 0
              ? "FindIntern only shows real reviews from verified student accounts—never seeded testimonials."
              : "Try clearing a rating or feature filter to see all feedback."}
          </p>
          {total > 0 && (
            <Button
              className="mt-4"
              size="sm"
              variant="secondary"
              onClick={() => {
                setFeatureFilter("");
                setRatingFilter(null);
                setHelpfulOnly(false);
              }}
            >
              Clear filters
            </Button>
          )}
        </div>
      )}
    </div>
  );
}
