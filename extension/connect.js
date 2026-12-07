// Runs only on the FindIntern site. Tells the page the extension is installed (it never changes
// the page itself), and lets the student connect it with one click: the page hands over a fresh
// token, which is stored with this site's own address. Only messages from this same page count.
const VERSION = chrome.runtime.getManifest().version;
const answer = (data) => window.postMessage({ source: "findintern-extension", ...data }, location.origin);
answer({ type: "here", version: VERSION }); // for a page that is already listening

window.addEventListener("message", async (event) => {
  if (event.source !== window || event.origin !== location.origin) return;
  const msg = event.data;
  if (!msg || msg.source !== "findintern") return;
  if (msg.type === "extension-ping") { answer({ type: "here", version: VERSION }); return; }
  if (msg.type !== "connect-extension") return;
  if (typeof msg.token !== "string" || !msg.token.startsWith("fi_")) {
    answer({ type: "connect-failed", error: "That isn't an extension token." });
    return;
  }
  const prev = await chrome.storage.local.get(["baseUrl", "token"]);
  await chrome.storage.local.set({ baseUrl: location.origin, token: msg.token });
  try {
    const me = await chrome.runtime.sendMessage({ type: "ping" });
    if (!me || !me.ok) throw new Error((me && me.error) || "FindIntern didn't answer.");
    answer({ type: "connected", email: me.data.email });
  } catch (err) {
    if (prev.token) await chrome.storage.local.set(prev);
    else await chrome.storage.local.remove(["baseUrl", "token"]);
    answer({ type: "connect-failed", error: String(err.message || err) });
  }
});
