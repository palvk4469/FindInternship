const $ = (id) => document.getElementById(id);
const send = (msg) => chrome.runtime.sendMessage(msg).then((r) => { if (!r.ok) throw new Error(r.error); return r.data; });
const show = (text, cls = "") => { $("message").textContent = text; $("message").className = cls; };
let kit = null;
let tab = null;

async function activeTab() {
  const [t] = await chrome.tabs.query({ active: true, currentWindow: true });
  return t;
}

async function load() {
  const { baseUrl, token } = await chrome.storage.local.get(["baseUrl", "token"]);
  if (!baseUrl || !token) { $("setup").hidden = false; return; }
  $("main").hidden = false;
  tab = await activeTab();
  if (/^https:\/\/(www\.)?leetcode\.com\//.test(tab.url || "")) {
    $("status").hidden = true;
    $("leetcode").hidden = false;
    return;
  }
  try {
    kit = await send({ type: "kit", url: tab.url });
  } catch (err) {
    // Internshala's apply form doesn't always name the listing: let the student pick it.
    if (/^https:\/\/(www\.)?internshala\.com\//.test(tab.url || "") && /No prepared/.test(err.message)) {
      await offerPicker();
      return;
    }
    $("status").textContent = err.message;
    return;
  }
  showKit();
}

async function offerPicker() {
  const list = await send({ type: "handoffs" }).catch(() => []);
  if (!list.length) {
    $("status").textContent = "No application to finish here. In FindIntern, press Apply on the internship first.";
    return;
  }
  $("status").hidden = true;
  $("picker").hidden = false;
  for (const a of list) {
    const b = document.createElement("button");
    b.className = "choice";
    b.textContent = `${a.role} · ${a.company}`;
    b.addEventListener("click", async () => {
      try {
        kit = await send({ type: "kit", url: tab.url, applicationId: a.application_id });
        $("picker").hidden = true;
        showKit();
      } catch (err) {
        show(err.message, "error");
      }
    });
    $("pickList").append(b);
  }
}

function showKit() {
  $("status").hidden = true;
  $("kit").hidden = false;
  $("role").textContent = kit.role;
  $("company").textContent = kit.company;
  if (kit.channel === "handoff") {
    const answers = kit.answers.length ? ` and ${kit.answers.length} saved answer${kit.answers.length === 1 ? "" : "s"}` : "";
    $("summary").textContent = kit.cover_letter
      ? `Your cover letter${answers} ready. Open the site's application form, then fill.`
      : `FindIntern couldn't write a cover letter for this one.${kit.answers.length ? " It can still fill your saved answers." : ""}`;
    $("hint").textContent = "FindIntern fills only your own letter and answers, and never presses Submit.";
    return;
  }
  $("summary").textContent = `${kit.items.length} answers ready${kit.has_resume ? " + your tailored resume" : ""}.`;
  if (kit.open_questions.length) {
    $("open").hidden = false;
    for (const q of kit.open_questions) { const li = document.createElement("li"); li.textContent = q; $("openList").append(li); }
  }
}

$("save").addEventListener("click", async () => {
  const baseUrl = $("baseUrl").value.trim().replace(/\/+$/, "");
  const token = $("token").value.trim();
  if (!/^https?:\/\//.test(baseUrl) || !token.startsWith("fi_")) { show("Enter the address and a token starting with fi_.", "error"); return; }
  const origin = new URL(baseUrl).origin + "/*";
  if (!/^http:\/\/(localhost|127\.0\.0\.1)/.test(baseUrl)) {
    const granted = await chrome.permissions.request({ origins: [origin] });
    if (!granted) { show("FindIntern needs permission to reach your server.", "error"); return; }
  }
  await chrome.storage.local.set({ baseUrl, token });
  try {
    const me = await send({ type: "ping" });
    show(`Connected as ${me.email}.`, "ok");
    $("setup").hidden = true;
    await load();
  } catch (err) {
    await chrome.storage.local.remove(["token"]);
    show(err.message, "error");
  }
});

$("fill").addEventListener("click", async () => {
  try {
    const resume = kit.has_resume ? (await send({ type: "resume", applicationId: kit.application_id })).data : "";
    await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ["extract_form.js", "fill.js"] });
    const letter = kit.channel === "handoff";
    const [{ result }] = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: (k, r, l) => (l ? window.__findinternFillLetter(k, r) : window.__findinternFill(k, r)),
      args: [kit, resume, letter],
    });
    if (letter) {
      if (kit.cover_letter && !result.letter) {
        show("Couldn't find the cover letter box. Open the application form, click into the box, then press Fill again.", "error");
        return;
      }
      const left = result.missing.length ? ` Answer these yourself: ${result.missing.join("; ")}.` : "";
      show(`Filled ${result.filled} field${result.filled === 1 ? "" : "s"}. Read it through, then press Submit on the page.${left}`, "ok");
      return;
    }
    const missing = result.missing.length ? ` Couldn't find: ${result.missing.join(", ")}.` : "";
    show(`Filled ${result.filled} field${result.filled === 1 ? "" : "s"}${result.resume ? " and attached your resume" : ""}. Review, then press Submit on the page.${missing}`, "ok");
  } catch (err) {
    show(err.message, "error");
  }
});

$("saveLeetcode").addEventListener("click", async () => {
  show("Reading your stats…");
  try {
    await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ["leetcode.js"] });
    const [{ result }] = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: () => window.__findinternLeetCode().then((r) => ({ ok: true, r }), (e) => ({ ok: false, error: e.message })),
    });
    if (!result.ok) throw new Error(result.error);
    const saved = await send({ type: "leetcode", payload: result.r });
    show(`Saved ${saved.solved_total} solved problems for ${saved.handle}. Open Practice in FindIntern to see them.`, "ok");
  } catch (err) {
    show(err.message, "error");
  }
});

$("done").addEventListener("click", async () => {
  try {
    const res = await send({ type: "submitted", applicationId: kit.application_id });
    show(res.message, "ok");
  } catch (err) {
    show(err.message, "error");
  }
});

$("disconnect").addEventListener("click", async (e) => {
  e.preventDefault();
  await chrome.storage.local.remove(["token"]);
  window.close();
});

load();
