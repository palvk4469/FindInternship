// Talks to the student's FindIntern server. Runs in the extension, so the token never
// reaches the job site's page.
async function settings() {
  const { baseUrl = "", token = "" } = await chrome.storage.local.get(["baseUrl", "token"]);
  return { baseUrl: baseUrl.replace(/\/+$/, ""), token };
}

async function call(path, options = {}) {
  const { baseUrl, token } = await settings();
  if (!baseUrl || !token) throw new Error("Open the extension and connect it to FindIntern first.");
  const res = await fetch(`${baseUrl}/api/extension${path}`, {
    ...options,
    headers: { Authorization: `Bearer ${token}`, ...(options.headers || {}) },
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `FindIntern answered ${res.status}`);
  }
  return res;
}

async function resumeBase64(path) {
  const res = await call(path);
  const bytes = new Uint8Array(await res.arrayBuffer());
  let binary = "";
  for (let i = 0; i < bytes.length; i += 0x8000) binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(binary);
}

chrome.runtime.onMessage.addListener((msg, _sender, reply) => {
  (async () => {
    if (msg.type === "ping") return (await call("/ping")).json();
    if (msg.type === "kit") {
      const pick = msg.applicationId ? `&application_id=${encodeURIComponent(msg.applicationId)}` : "";
      return (await call(`/kit?url=${encodeURIComponent(msg.url)}${pick}`)).json();
    }
    if (msg.type === "handoffs") return (await call("/handoffs")).json();
    if (msg.type === "resume") return { data: await resumeBase64(`/applications/${msg.applicationId}/resume`) };
    if (msg.type === "resumeFile") return { data: await resumeBase64(`/resumes/${msg.resumeId}`) };
    if (msg.type === "quick") {
      const res = await call("/quick-plan", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: msg.url, fields: msg.fields }),
      });
      return res.json();
    }
    if (msg.type === "leetcode") {
      const res = await call("/coding/leetcode", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(msg.payload),
      });
      return res.json();
    }
    if (msg.type === "submitted") return (await call(`/applications/${msg.applicationId}/submitted`, { method: "POST" })).json();
    throw new Error(`Unknown message ${msg.type}`);
  })().then((data) => reply({ ok: true, data }), (err) => reply({ ok: false, error: err.message }));
  return true; // async reply
});
