import type { ApplicationStatus } from "./types";

/** Window event: the "waiting for you" count in the app shell should refresh. */
export const APPLICATIONS_CHANGED = "findintern:applications-changed";

export const STATUS_LABEL: Record<ApplicationStatus, string> = {
  preparing: "Preparing",
  ready: "Ready to send",
  queued: "Sending soon",
  submitting: "Sending",
  submitted: "Applied",
  replied: "Replied",
  needs_action: "Needs you",
  skipped: "Skipped",
  failed: "Failed",
  withdrawn: "Withdrawn",
};

export const STATUS_TONE: Record<ApplicationStatus, "neutral" | "success" | "warning" | "error"> = {
  preparing: "neutral",
  ready: "warning",
  queued: "neutral",
  submitting: "neutral",
  submitted: "success",
  replied: "success",
  needs_action: "warning",
  skipped: "neutral",
  failed: "error",
  withdrawn: "neutral",
};
