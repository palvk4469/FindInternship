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

// Waits between tries when the server can't be reached: 3 s, 6 s, 12 s, then every 30 s.
const RETRY_MS = [3000, 6000, 12000, 30000];

/** Loads the current user; sends visitors without a valid session to /login. */
export function AuthProvider({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [offline, setOffline] = useState(false);
  const [attempt, setAttempt] = useState(0);

  /** Loads the user. False when the server couldn't be reached (busy, or the network). */
  const load = useCallback(async (): Promise<boolean> => {
    try {
      setUser(await api<User>("/auth/me", { timeoutMs: 15000 }));
      setOffline(false);
      return true;
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        // Clear a stale cookie first, or the proxy would bounce /login back here.
        await api("/auth/logout", { method: "POST" }).catch(() => undefined);
        const next = encodeURIComponent(window.location.pathname);
        router.replace(`/login?next=${next}`);
        return true;
      }
      return false;
    }
  }, [router]);

  const refresh = useCallback(async () => {
    await load();
  }, [load]);

  const logout = useCallback(async () => {
    await api("/auth/logout", { method: "POST" });
    router.replace("/login");
  }, [router]);

  useEffect(() => {
    // Server busy or unreachable: say so and keep trying, instead of loading forever.
    let timer: ReturnType<typeof setTimeout> | undefined;
    let live = true;
    // Fetching on mount is the point of this effect; setState happens after the await.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load().then((ok) => {
      if (ok || !live) return;
      setOffline(true);
      timer = setTimeout(() => setAttempt((a) => a + 1), RETRY_MS[Math.min(attempt, RETRY_MS.length - 1)]);
    });
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [load, attempt]);

  if (!user) {
    return (
      <div className="flex flex-1 flex-col items-center justify-center gap-3 px-6 text-center text-sm text-zinc-500">
        {offline ? (
          <>
            <p>Can&apos;t reach FindIntern right now. Trying again…</p>
            <button
              type="button"
              onClick={() => setAttempt((a) => a + 1)}
              className="rounded-full bg-blue-600 px-4 py-2 font-medium text-white"
            >
              Try again
            </button>
          </>
        ) : (
          "Loading…"
        )}
      </div>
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
