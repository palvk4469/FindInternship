"use client";

import { useSyncExternalStore } from "react";
import { Moon, Sun } from "lucide-react";

const STORAGE_KEY = "fi_theme";
const EVENT_NAME = "fi-theme-change";

type ResolvedTheme = "light" | "dark";

function resolveTheme(): ResolvedTheme {
  return document.documentElement.classList.contains("dark") ? "dark" : "light";
}

// Same colours as `viewport.themeColor` in app/layout.tsx: the phone's browser bar follows the
// chosen theme, not only the system's.
const BAR_COLOR: Record<ResolvedTheme, string> = { light: "#f2f2f7", dark: "#000000" };

function applyTheme(next: ResolvedTheme) {
  document.documentElement.classList.toggle("dark", next === "dark");
  document.documentElement.style.colorScheme = next;
  document
    .querySelectorAll<HTMLMetaElement>('meta[name="theme-color"]')
    .forEach((meta) => meta.setAttribute("content", BAR_COLOR[next]));
}

function subscribe(callback: () => void) {
  const media = window.matchMedia("(prefers-color-scheme: dark)");
  const onMedia = () => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (saved !== "light" && saved !== "dark") {
        applyTheme(media.matches ? "dark" : "light");
        callback();
      }
    } catch {
      /* ignore storage access errors */
    }
  };
  const onStorage = (e: StorageEvent) => {
    if (e.key === STORAGE_KEY) {
      const next: ResolvedTheme =
        e.newValue === "dark" || (e.newValue !== "light" && media.matches) ? "dark" : "light";
      applyTheme(next);
      callback();
    }
  };
  const onCustom = () => callback();
  applyTheme(resolveTheme()); // the bar colour, once the page's meta tags exist

  media.addEventListener("change", onMedia);
  window.addEventListener("storage", onStorage);
  window.addEventListener(EVENT_NAME, onCustom);
  return () => {
    media.removeEventListener("change", onMedia);
    window.removeEventListener("storage", onStorage);
    window.removeEventListener(EVENT_NAME, onCustom);
  };
}

export function ThemeToggle({ className = "" }: { className?: string }) {
  const theme = useSyncExternalStore<ResolvedTheme | null>(
    subscribe,
    resolveTheme,
    () => null,
  );

  function toggle() {
    const current = resolveTheme();
    const next: ResolvedTheme = current === "dark" ? "light" : "dark";
    applyTheme(next);
    try {
      localStorage.setItem(STORAGE_KEY, next);
    } catch {
      /* ignore storage access errors */
    }
    window.dispatchEvent(new Event(EVENT_NAME));
  }

  const label = theme === "dark" ? "Switch to light mode" : "Switch to dark mode";

  return (
    <button
      type="button"
      onClick={toggle}
      aria-label={label}
      title={label}
      className={`pressable inline-flex size-9 items-center justify-center rounded-full text-label-2 hover:bg-fill hover:text-label ${className}`}
    >
      {theme === "dark" ? (
        <Sun className="size-4" />
      ) : theme === "light" ? (
        <Moon className="size-4" />
      ) : (
        <span className="size-4" aria-hidden />
      )}
    </button>
  );
}
