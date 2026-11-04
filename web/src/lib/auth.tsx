"use client";

import { useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useState } from "react";

import { ApiError, api } from "./api";
import type { User } from "./types";

type AuthState = {
  user: User | null;
  refresh: () => Promise<void>;
  logout: () => Promise<void>;
};

const AuthContext = createContext<AuthState | null>(null);

export const PENDING_EMAIL_KEY = "fi_pending_email";

/** Loads the current user; sends visitors without a valid session to /login. */
export function AuthProvider({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);

  const refresh = useCallback(async () => {
    try {
      setUser(await api<User>("/auth/me"));
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        // Clear a stale cookie first, or the proxy would bounce /login back here.
        await api("/auth/logout", { method: "POST" }).catch(() => undefined);
        const next = encodeURIComponent(window.location.pathname);
        router.replace(`/login?next=${next}`);
      } else {
        throw err;
      }
    }
  }, [router]);

  const logout = useCallback(async () => {
    await api("/auth/logout", { method: "POST" });
    router.replace("/login");
  }, [router]);

  useEffect(() => {
    // Fetching on mount is the point of this effect; setState happens after the await.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void refresh();
  }, [refresh]);

  if (!user) {
    return (
      <div className="flex flex-1 items-center justify-center text-sm text-zinc-500">Loading…</div>
    );
  }
  return <AuthContext.Provider value={{ user, refresh, logout }}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}

/** Where to go after logging in: the `next` query param if it's a local path. */
export function nextPath(fallback = "/dashboard"): string {
  const next = new URLSearchParams(window.location.search).get("next");
  // Same-site paths only. Browsers read "/\\evil.example" as "//evil.example".
  return next && /^\/(?![/\\])/.test(next) && !next.includes("\\") ? next : fallback;
}
