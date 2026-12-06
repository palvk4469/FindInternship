"use client";

import { ErrorView } from "@/components/error-view";

/** Keeps the sidebar and tab bar when a page fails. */
export default function AppError(props: { error: Error & { digest?: string }; retry: () => void }) {
  return <ErrorView {...props} home />;
}
