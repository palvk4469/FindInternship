"use client";

import { useEffect, useState } from "react";

import { Alert, Badge, Button, Card, Input, Select, Toggle, useAction } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Message, SavedAnswer, Settings } from "@/lib/types";

const PROVIDERS = [
  { value: "gemini", label: "Google Gemini (free tier available)", keyUrl: "https://aistudio.google.com/apikey" },
  { value: "openai", label: "OpenAI", keyUrl: "https://platform.openai.com/api-keys" },
  { value: "anthropic", label: "Anthropic Claude", keyUrl: "https://console.anthropic.com/settings/keys" },
  { value: "groq", label: "Groq", keyUrl: "https://console.groq.com/keys" },
  { value: "ollama", label: "Ollama (runs on your computer, no key)", keyUrl: "https://ollama.com" },
];

const SMTP_PRESETS: Record<string, { host: string; port: number; starttls: boolean }> = {
  gmail: { host: "smtp.gmail.com", port: 587, starttls: true },
  outlook: { host: "smtp.office365.com", port: 587, starttls: true },
  zoho: { host: "smtp.zoho.in", port: 587, starttls: true },
};

export function EmailSettings({ onVerified }: { onVerified?: () => void }) {
  const { refresh } = useAuth();
  const [s, setS] = useState<Settings | null>(null);
  const [password, setPassword] = useState("");
  const save = useAction();
  const test = useAction();

  useEffect(() => {
    void api<Settings>("/settings").then(setS);
  }, []);
  if (!s) return null;

  async function saveAndTest(e: React.FormEvent) {
    e.preventDefault();
    if (!s) return;
    const body: Record<string, unknown> = {
      smtp_host: s.smtp_host, smtp_port: s.smtp_port, smtp_username: s.smtp_username,
      smtp_starttls: s.smtp_starttls, smtp_from_name: s.smtp_from_name,
    };
    if (password) body.smtp_password = password;
    const saved = await save.run(() => api<Settings>("/settings", { method: "PUT", json: body }));
    if (!saved) return;
    setPassword("");
    const ok = await test.run(() => api<Message>("/settings/smtp/test", { method: "POST" }), (r) => r.message);
    setS(await api<Settings>("/settings"));
    await refresh();
    if (ok) onVerified?.();
  }

  return (
    <Card
      title="Send applications from your email"
      description="Recruiters get applications from your own address and reply to you directly. Your password is encrypted and never shown again."
      actions={s.smtp_verified ? <Badge tone="success">Working</Badge> : <Badge tone="warning">Not set up</Badge>}
    >
      <form onSubmit={saveAndTest} className="grid gap-4 sm:grid-cols-2">
        <Select
          label="Email provider"
          className="sm:col-span-2"
          value={Object.entries(SMTP_PRESETS).find(([, p]) => p.host === s.smtp_host)?.[0] ?? (s.smtp_host ? "custom" : "")}
          onChange={(e) => {
            const preset = SMTP_PRESETS[e.target.value];
            if (preset) setS({ ...s, smtp_host: preset.host, smtp_port: preset.port, smtp_starttls: preset.starttls });
            else setS({ ...s, smtp_host: "" });
          }}
        >
          <option value="">Choose…</option>
          <option value="gmail">Gmail</option>
          <option value="outlook">Outlook / Microsoft 365</option>
          <option value="zoho">Zoho Mail</option>
          <option value="custom">Other (custom SMTP)</option>
        </Select>
        {s.smtp_host === "smtp.gmail.com" && (
          <div className="sm:col-span-2">
            <Alert tone="info">
              Gmail needs an <strong>App Password</strong>, not your normal password: turn on 2-Step Verification, then create one at{" "}
              <a className="underline" href="https://myaccount.google.com/apppasswords" target="_blank" rel="noreferrer">myaccount.google.com/apppasswords</a>.
            </Alert>
          </div>
        )}
        <Input label="Your email address" type="email" required value={s.smtp_username} onChange={(e) => setS({ ...s, smtp_username: e.target.value })} />
        <Input label="Name recruiters see" value={s.smtp_from_name} onChange={(e) => setS({ ...s, smtp_from_name: e.target.value })} placeholder="Asha Verma" />
        <Input
          label={s.smtp_password_set ? "Password (saved; leave blank to keep)" : "App password"}
          type="password"
          autoComplete="off"
          required={!s.smtp_password_set}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        <div className="grid grid-cols-2 gap-3">
          <Input label="SMTP server" required value={s.smtp_host} onChange={(e) => setS({ ...s, smtp_host: e.target.value })} />
          <Input label="Port" type="number" required value={s.smtp_port} onChange={(e) => setS({ ...s, smtp_port: Number(e.target.value) })} />
        </div>
        <div className="sm:col-span-2">
          <Toggle label="Use STARTTLS" hint="Leave on for port 587. Port 465 uses TLS automatically." checked={s.smtp_starttls} onChange={(smtp_starttls) => setS({ ...s, smtp_starttls })} />
        </div>
        {(save.error || test.error) && <div className="sm:col-span-2"><Alert tone="error">{save.error ?? test.error}</Alert></div>}
        {test.success && <div className="sm:col-span-2"><Alert tone="success">{test.success}</Alert></div>}
        <Button type="submit" className="w-fit" loading={save.pending || test.pending}>Save &amp; send test email</Button>
      </form>
    </Card>
  );
}

export function AISettings({ onSaved }: { onSaved?: () => void }) {
  const { refresh } = useAuth();
  const [s, setS] = useState<Settings | null>(null);
  const [apiKey, setApiKey] = useState("");
  const save = useAction();
  const test = useAction();

  useEffect(() => {
    void api<Settings>("/settings").then(setS);
  }, []);
  if (!s) return null;

  const provider = s.llm_provider || s.llm_server_default;
  const info = PROVIDERS.find((p) => p.value === provider);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!s) return;
    const body: Record<string, unknown> = { llm_provider: provider, llm_model: s.llm_model };
    if (apiKey) body.llm_api_key = apiKey;
    const saved = await save.run(() => api<Settings>("/settings", { method: "PUT", json: body }));
    if (!saved) return;
    setS(saved);
    setApiKey("");
    await refresh();
    if (saved.llm_available) {
      await test.run(() => api<Message>("/settings/llm/test", { method: "POST" }), (r) => r.message);
    }
    onSaved?.();
  }

  return (
    <Card
      title="AI assistant"
      description="Reads your resumes, scores job matches and tailors applications. Without it, FindIntern still works with basic matching."
      actions={s.llm_available ? <Badge tone="success">Ready</Badge> : <Badge tone="warning">No key</Badge>}
    >
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <Select label="Provider" className="sm:col-span-2" value={provider} onChange={(e) => setS({ ...s, llm_provider: e.target.value, llm_model: "" })}>
          {PROVIDERS.map((p) => <option key={p.value} value={p.value}>{p.label}</option>)}
        </Select>
        {provider !== "ollama" && (
          <Input
            label={s.llm_key_set ? "API key (saved; leave blank to keep)" : "API key"}
            type="password"
            autoComplete="off"
            value={apiKey}
            onChange={(e) => setApiKey(e.target.value)}
            hint={info ? `Get one at ${info.keyUrl.replace("https://", "")}` : undefined}
          />
        )}
        <Input label="Model (optional)" value={s.llm_model} onChange={(e) => setS({ ...s, llm_model: e.target.value })} placeholder="Leave blank for the recommended model" />
        {(save.error || test.error) && <div className="sm:col-span-2"><Alert tone="error">{save.error ?? test.error}</Alert></div>}
        {test.success && <div className="sm:col-span-2"><Alert tone="success">{test.success}</Alert></div>}
        <Button type="submit" className="w-fit" loading={save.pending || test.pending}>Save &amp; test</Button>
      </form>
    </Card>
  );
}

export function NotificationSettings() {
  const [s, setS] = useState<Settings | null>(null);
  const save = useAction();
  useEffect(() => {
    void api<Settings>("/settings").then(setS);
  }, []);
  if (!s) return null;
  return (
    <Card title="Notifications" description="Emails from FindIntern to you (verification codes and ready-to-apply hand-offs are always sent).">
      <div className="flex items-center gap-4">
        <Toggle
          label="Daily digest"
          hint="Around 8 am: new matches, what's waiting for you, and what was sent."
          checked={s.digest_enabled}
          onChange={async (digest_enabled) => {
            const saved = await save.run(() => api<Settings>("/settings", { method: "PUT", json: { digest_enabled } }));
            if (saved) setS(saved);
          }}
        />
        {save.error && <span className="text-sm text-red-600">{save.error}</span>}
      </div>
    </Card>
  );
}

export function SavedAnswers() {
  const [rows, setRows] = useState<SavedAnswer[] | null>(null);
  useEffect(() => {
    void api<SavedAnswer[]>("/answers").then(setRows);
  }, []);
  if (!rows) return null;
  return (
    <Card title="Remembered answers" description="Answers you gave on application forms. FindIntern reuses them on similar questions.">
      {rows.length === 0 ? (
        <p className="text-sm text-zinc-500">None yet. They appear after you answer a form question.</p>
      ) : (
        <ul className="divide-y divide-zinc-200 text-sm dark:divide-zinc-800">
          {rows.map((r) => (
            <li key={r.id} className="flex items-start gap-3 py-2">
              <div className="flex-1">
                <p className="font-medium">{r.question}</p>
                <p className="text-zinc-600 dark:text-zinc-400">{r.answer}</p>
              </div>
              <button
                className="text-xs text-red-600 underline"
                onClick={async () => { await api(`/answers/${r.id}`, { method: "DELETE" }); setRows(rows.filter((x) => x.id !== r.id)); }}
              >
                Forget
              </button>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

type Token = { id: string; name: string; prefix: string; created_at: string; last_used_at: string | null };

export function ExtensionTokens() {
  const [tokens, setTokens] = useState<Token[] | null>(null);
  const [fresh, setFresh] = useState<string | null>(null);
  const create = useAction();
  const reload = () => api<Token[]>("/tokens").then(setTokens);
  useEffect(() => {
    void reload();
  }, []);
  if (!tokens) return null;
  return (
    <Card
      title="Browser extension"
      description="Fills your prepared answers and resume into application forms you open. You still press Submit, so it works on forms with bot protection too."
    >
      <div className="flex flex-col gap-4 text-sm">
        <ol className="list-decimal pl-5 text-zinc-600 dark:text-zinc-400">
          <li>In Chrome, Edge or Brave open <code>chrome://extensions</code>, turn on Developer mode and “Load unpacked” the <code>extension/</code> folder from FindIntern.</li>
          <li>Create a token below and paste it, with this site&apos;s address ({typeof window !== "undefined" ? window.location.origin : ""}), into the extension.</li>
        </ol>
        {fresh && (
          <Alert tone="success">
            <p className="font-medium">Copy this token now; it won&apos;t be shown again.</p>
            <div className="mt-2 flex gap-2">
              <code className="flex-1 overflow-x-auto rounded bg-white px-2 py-1 dark:bg-zinc-900">{fresh}</code>
              <Button variant="secondary" onClick={() => navigator.clipboard.writeText(fresh)}>Copy</Button>
            </div>
          </Alert>
        )}
        {create.error && <Alert tone="error">{create.error}</Alert>}
        <Button
          className="w-fit"
          loading={create.pending}
          onClick={async () => {
            const t = await create.run(() => api<Token & { token: string }>("/tokens", { json: { name: "Browser extension" } }));
            if (t) { setFresh(t.token); await reload(); }
          }}
        >
          Create token
        </Button>
        {tokens.length > 0 && (
          <ul className="divide-y divide-zinc-200 dark:divide-zinc-800">
            {tokens.map((t) => (
              <li key={t.id} className="flex items-center gap-3 py-2">
                <code>{t.prefix}…</code>
                <span className="flex-1 text-zinc-500">
                  {t.last_used_at ? `last used ${new Date(t.last_used_at).toLocaleString()}` : "never used"}
                </span>
                <button className="text-xs text-red-600 underline" onClick={async () => { await api(`/tokens/${t.id}`, { method: "DELETE" }); await reload(); }}>
                  Revoke
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Card>
  );
}
