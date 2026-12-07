"use client";

import { useEffect, useState } from "react";

type ExtensionMessage = { source?: string; type?: string; version?: string; email?: string; error?: string } | null;

/** The installed extension's version, or null. Asks the extension's script on this page. */
export function useExtensionVersion(): string | null {
  const [version, setVersion] = useState<string | null>(null);
  useEffect(() => {
    function onMessage(event: MessageEvent) {
      const data = event.data as ExtensionMessage;
      if (event.source === window && data?.source === "findintern-extension" && data.type === "here") {
        setVersion(data.version ?? "");
      }
    }
    window.addEventListener("message", onMessage);
    window.postMessage({ source: "findintern", type: "extension-ping" }, window.location.origin);
    return () => window.removeEventListener("message", onMessage);
  }, []);
  return version;
}

/** Hand a fresh token to the installed extension. Resolves with the account it connected as. */
export function connectExtension(token: string, timeoutMs = 15_000): Promise<string> {
  return new Promise((resolve, reject) => {
    const timer = window.setTimeout(() => {
      window.removeEventListener("message", onMessage);
      reject(new Error("The extension didn't answer. Reload this page and try again."));
    }, timeoutMs);
    function onMessage(event: MessageEvent) {
      const data = event.data as ExtensionMessage;
      if (event.source !== window || data?.source !== "findintern-extension" || data.type === "here") return;
      window.clearTimeout(timer);
      window.removeEventListener("message", onMessage);
      if (data.type === "connected") resolve(data.email ?? "");
      else reject(new Error(data.error || "The extension couldn't connect."));
    }
    window.addEventListener("message", onMessage);
    window.postMessage({ source: "findintern", type: "connect-extension", token }, window.location.origin);
  });
}
