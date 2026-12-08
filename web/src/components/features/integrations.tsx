"use client";

import { useEffect, useState } from "react";
import {
  Bell,
  Bot,
  Check,
  Copy,
  FileQuestion,
  Key,
  Inbox,
  Mail,
  Puzzle,
  Send,
  Trash2,
} from "lucide-react";

import { Alert, Badge, Button, Card, Input, Select, Toggle, useAction } from "@/components/ui";
import { ExtensionInstallSteps } from "@/components/features/extension-install";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { connectExtension, useExtensionVersion } from "@/lib/extension";
import type { Message, SavedAnswer, Settings } from "@/lib/types";

const PROVIDERS = [
  { value: "gemini", label: "Google Gemini (free tier available)", keyUrl: "https://aistudio.google.com/apikey" },
  { value: "openai", label: "OpenAI", keyUrl: "https://platform.openai.com/api-keys" },
  { value: "anthropic", label: "Anthropic Claude", keyUrl: "https://console.anthropic.com/settings/keys" },
  { value: "groq", label: "Groq", keyUrl: "https://console.groq.com/keys" },
  { value: "openrouter", label: "OpenRouter (free models available)", keyUrl: "https://openrouter.ai/settings/keys" },
  { value: "ollama", label: "Ollama (runs locally, no key needed)", keyUrl: "https://ollama.com" },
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
  const [custom, setCustom] = useState(false);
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
      smtp_host: s.smtp_host,
      smtp_port: s.smtp_port,
      smtp_username: s.smtp_username,
      smtp_starttls: s.smtp_starttls,
      smtp_from_name: s.smtp_from_name,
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
    <div id="email" className="scroll-mt-20">
    <Card
      title="Your email account"
      description="Applications are sent from your own address, so recruiters reply straight to you. Your password is stored encrypted."
      icon={<Mail className="size-5 text-indigo-500" />}
      actions={
        s.smtp_verified ? (
          <Badge tone="success">Verified</Badge>
        ) : (
          <Badge tone="warning">{s.smtp_password_set ? "Not verified" : "Not set up"}</Badge>
        )
      }
    >
      <form onSubmit={saveAndTest} className="grid gap-4 sm:grid-cols-2">
        <Select
          label="Email Provider Preset"
          className="sm:col-span-2"
          value={
            custom
              ? "custom"
              : s.smtp_host === "smtp.gmail.com"
              ? "gmail"
              : s.smtp_host === "smtp.office365.com"
              ? "outlook"
              : s.smtp_host === "smtp.zoho.in"
              ? "zoho"
              : s.smtp_host
              ? "custom"
              : ""
          }
          onChange={(e) => {
            const preset = SMTP_PRESETS[e.target.value];
            setCustom(e.target.value === "custom");
            if (e.target.value === "custom") setS({ ...s, smtp_host: "" });
            if (preset) setS({ ...s, smtp_host: preset.host, smtp_port: preset.port, smtp_starttls: preset.starttls });
          }}
        >
          <option value="">Select email provider…</option>
          <option value="gmail">Gmail / Google Workspace</option>
          <option value="outlook">Outlook / Microsoft 365</option>
          <option value="zoho">Zoho Mail</option>
          <option value="custom">Other / Custom SMTP</option>
        </Select>

        {s.smtp_host === "smtp.gmail.com" && (
          <div className="sm:col-span-2">
            <Alert tone="info">
              Gmail requires a generated <strong>App Password</strong> instead of your regular account password.
              Enable 2-Step Verification, then create one at{" "}
              <a className="underline font-semibold" href="https://myaccount.google.com/apppasswords" target="_blank" rel="noreferrer">
                myaccount.google.com/apppasswords
              </a>.
            </Alert>
          </div>
        )}

        <Input
          label="Your email address"
          type="email"
          required
          placeholder="yourname@gmail.com"
          value={s.smtp_username}
          onChange={(e) => setS({ ...s, smtp_username: e.target.value })}
        />
        <Input
          label="Display Name"
          placeholder="Asha Verma"
          value={s.smtp_from_name}
          onChange={(e) => setS({ ...s, smtp_from_name: e.target.value })}
        />

        <Input
          label={s.smtp_password_set ? "App Password (saved; leave blank to keep)" : "App Password"}
          type="password"
          autoComplete="off"
          required={!s.smtp_password_set}
          placeholder="••••••••••••••••"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />

        <div className="grid grid-cols-2 gap-3">
          <Input
            label="SMTP Host"
            required
            value={s.smtp_host}
            onChange={(e) => setS({ ...s, smtp_host: e.target.value })}
          />
          <Input
            label="Port"
            type="number"
            required
            value={s.smtp_port}
            onChange={(e) => setS({ ...s, smtp_port: Number(e.target.value) })}
          />
        </div>

        <div className="sm:col-span-2">
          <Toggle
            label="Use STARTTLS"
            hint="Recommended for port 587. Port 465 automatically initiates direct TLS."
            checked={s.smtp_starttls}
            onChange={(smtp_starttls) => setS({ ...s, smtp_starttls })}
          />
        </div>

        {(save.error || test.error) && (
          <div className="sm:col-span-2">
            <Alert tone="error">{save.error ?? test.error}</Alert>
          </div>
        )}
        {test.success && (
          <div className="sm:col-span-2">
            <Alert tone="success">{test.success}</Alert>
          </div>
        )}

        <div className="sm:col-span-2 border-t border-separator pt-3">
          <Button
            type="submit"
            className="w-fit"
            loading={save.pending || test.pending}
            icon={<Send className="size-4" />}
          >
            Save &amp; send test email
          </Button>
        </div>
      </form>
    </Card>
    </div>
  );
}

export function ReplyTracking() {
  const [s, setS] = useState<Settings | null>(null);
  const test = useAction();
  const off = useAction();

  useEffect(() => {
    void api<Settings>("/settings").then(setS);
  }, []);
  if (!s) return null;

  async function turnOn() {
    const done = await test.run(() => api<Message>("/settings/imap/test", { method: "POST" }), (r) => r.message);
    setS(await api<Settings>("/settings"));
    return done;
  }

  async function turnOff() {
    const saved = await off.run(() => api<Settings>("/settings", { method: "PUT", json: { imap_enabled: false } }));
    if (saved) setS(saved);
  }

  return (
    <Card
      title="Reply tracking"
      icon={<Inbox className="size-4" />}
      actions={s.imap_enabled ? <Badge tone="success">On</Badge> : <Badge>Off</Badge>}
      description="Notice when a company answers, and when Internshala, Naukri, Indeed or LinkedIn confirms, shortlists or turns down an application you made there. Your applications update by themselves."
    >
      <div className="space-y-3 text-sm text-zinc-600 dark:text-zinc-400">
        <ul className="list-disc space-y-1 pl-5">
          <li>
            Reads your inbox{s.imap_host ? <> at <span className="font-mono">{s.imap_host}</span></> : null} in read-only mode,
            with the same app password. Nothing is marked as read, moved or deleted.
          </li>
          <li>
            Only opens replies to emails FindIntern sent, and emails from job sites (Internshala, Naukri, Indeed,
            LinkedIn, Unstop, Wellfound, foundit). Other mail is never opened.
          </li>
          <li>
            Keeps only what changed (applied, shortlisted, not selected, offer, or the kind of reply) and when. Never the
            text.
          </li>
        </ul>
        {!s.smtp_verified && <Alert tone="warning">Connect and test your email above first.</Alert>}
        {s.imap_error && <Alert tone="error">{s.imap_error}</Alert>}
        {(test.error || off.error) && <Alert tone="error">{test.error ?? off.error}</Alert>}
        {test.success && <Alert tone="success">{test.success}</Alert>}
        {s.imap_checked_at && s.imap_enabled && (
          <p className="text-xs">Last checked {new Date(s.imap_checked_at).toLocaleString()}.</p>
        )}
        <div className="flex flex-wrap gap-2">
          <Button
            onClick={() => void turnOn()}
            loading={test.pending}
            disabled={!s.smtp_verified}
            icon={<Inbox className="size-4" />}
          >
            {s.imap_enabled ? "Test again" : "Turn on reply tracking"}
          </Button>
          {s.imap_enabled && (
            <Button variant="secondary" onClick={() => void turnOff()} loading={off.pending}>
              Turn off
            </Button>
          )}
        </div>
      </div>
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
    <div id="ai" className="scroll-mt-20">
      <Card
        title="AI provider (optional, Gemini is free)"
        description="Reads your resume more accurately, scores matches, tailors resumes and drafts form answers. Without it, FindIntern reads what it can and uses keyword matching. Adding a key re-reads your resume automatically."
        icon={<Bot className="size-5 text-emerald-500" />}
        actions={
          s.using_own_key ? (
            <Badge tone="success">Own key · Unlimited</Badge>
          ) : s.llm_available ? (
            <Badge tone={s.shared_ai_exhausted ? "warning" : "brand"}>
              {s.shared_ai_exhausted ? "Shared quota used" : "Shared AI"}
            </Badge>
          ) : (
            <Badge tone="warning">No Key</Badge>
          )
        }
      >
        {!s.using_own_key && s.shared_ai_limit > 0 && (
          <div className="mb-4 flex flex-col gap-2 rounded-2xl border glass p-4 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-semibold text-label">
                Free shared AI today: {s.shared_ai_used} / {s.shared_ai_limit} calls
              </span>
              <a
                href="https://aistudio.google.com/apikey"
                target="_blank"
                rel="noreferrer"
                className="font-semibold text-tint hover:underline underline-offset-4"
              >
                Get free Gemini key (2 min) →
              </a>
            </div>
            <div className="h-2 overflow-hidden rounded-full bg-fill-strong">
              <div
                className={`h-full rounded-full transition-all duration-300 ${
                  s.shared_ai_exhausted ? "bg-amber-500" : "bg-emerald-500"
                }`}
                style={{ width: `${Math.min(100, Math.round((s.shared_ai_used / s.shared_ai_limit) * 100))}%` }}
              />
            </div>
            {s.shared_ai_exhausted && (
              <p className="text-amber-700 dark:text-amber-300">
                Daily shared quota reached. Paste your own free Gemini key below for unlimited matching, tailoring, and outreach drafts.
              </p>
            )}
          </div>
        )}
        <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <Select
          label="AI Provider"
          className="sm:col-span-2"
          value={provider}
          onChange={(e) => setS({ ...s, llm_provider: e.target.value, llm_model: "" })}
        >
          {PROVIDERS.map((p) => (
            <option key={p.value} value={p.value}>
              {p.label}
            </option>
          ))}
        </Select>

        {provider !== "ollama" && (
          <Input
            label={s.llm_key_set ? "API Key (saved; leave blank to keep)" : "API Key"}
            type="password"
            autoComplete="off"
            value={apiKey}
            placeholder="AIzaSy... / sk-..."
            onChange={(e) => setApiKey(e.target.value)}
            hint={info ? `Obtain at ${info.keyUrl.replace("https://", "")}` : undefined}
          />
        )}

        <Input
          label="Model Override (Optional)"
          value={s.llm_model}
          onChange={(e) => setS({ ...s, llm_model: e.target.value })}
          placeholder="Leave blank for recommended default"
        />

        {(save.error || test.error) && (
          <div className="sm:col-span-2">
            <Alert tone="error">{save.error ?? test.error}</Alert>
          </div>
        )}
        {test.success && (
          <div className="sm:col-span-2">
            <Alert tone="success">{test.success}</Alert>
          </div>
        )}

        <div className="sm:col-span-2 border-t border-separator pt-3">
          <Button
            type="submit"
            className="w-fit"
            loading={save.pending || test.pending}
            icon={<Check className="size-4" />}
          >
            Save &amp; test model
          </Button>
        </div>
      </form>
      </Card>
    </div>
  );
}

export function NotificationSettings() {
  const [s, setS] = useState<Settings | null>(null);
  const [telegramUrl, setTelegramUrl] = useState<string | null>(null);
  const save = useAction();

  useEffect(() => {
    void api<Settings>("/settings").then(setS);
  }, []);
  if (!s) return null;

  async function update(patch: Partial<Settings>) {
    const saved = await save.run(() => api<Settings>("/settings", { method: "PUT", json: patch }));
    if (saved) setS(saved);
  }

  async function connectTelegram() {
    const link = await save.run(() => api<{ url: string }>("/settings/telegram/link", { method: "POST" }));
    if (link) {
      setTelegramUrl(link.url);
      window.open(link.url, "_blank", "noopener");
    }
  }

  async function disconnectTelegram() {
    await save.run(() => api("/settings/telegram", { method: "DELETE" }));
    setTelegramUrl(null);
    setS(await api<Settings>("/settings"));
  }

  return (
    <Card
      title="Notifications"
      description="Instant alerts for new jobs, a daily summary, and alerts when an application needs you."
      icon={<Bell className="size-5 text-zinc-500" />}
    >
      <div className="flex flex-col gap-5">
        <Toggle
          label="Instant job alerts"
          hint="As soon as FindIntern finds a new job from a company you follow, a saved search, or a strong match. Grouped, at most every 30 minutes and 6 a day."
          checked={s.alerts_enabled}
          onChange={(alerts_enabled) => update({ alerts_enabled })}
        />
        {s.alerts_enabled && (
          <div className="flex flex-col gap-4 border-l-2 border-separator pl-4">
            <Toggle
              label="By email"
              hint="Sent to your account email."
              checked={s.alerts_email}
              onChange={(alerts_email) => update({ alerts_email })}
            />
            {s.telegram_available && (
              <div className="flex flex-col gap-3">
                <div className="flex flex-wrap items-center gap-3">
                  <span className="text-sm font-medium text-zinc-900 dark:text-white">On Telegram</span>
                  {s.telegram_connected ? (
                    <>
                      <Badge tone="success">Connected</Badge>
                      <Button size="sm" variant="ghost" onClick={disconnectTelegram}>
                        Disconnect
                      </Button>
                    </>
                  ) : (
                    <>
                      <Button size="sm" variant="secondary" icon={<Send className="size-3.5" />} onClick={connectTelegram}>
                        Connect Telegram
                      </Button>
                      {telegramUrl && (
                        <span className="text-xs text-zinc-500 dark:text-zinc-400">
                          Press <strong>Start</strong> in Telegram, then{" "}
                          <button className="underline" onClick={async () => setS(await api<Settings>("/settings"))}>
                            refresh
                          </button>
                          . Didn&apos;t open?{" "}
                          <a href={telegramUrl} target="_blank" rel="noreferrer" className="underline">
                            Open the link
                          </a>
                          .
                        </span>
                      )}
                    </>
                  )}
                </div>

                {s.telegram_connected && (
                  <div className="flex flex-col gap-3 rounded-xl border border-separator bg-fill p-3.5">
                    <Toggle
                      label="Daily top picks on Telegram"
                      hint="Sends your 3 strongest new matches each day with one-tap buttons to draft an email, save, or skip."
                      checked={s.picks_enabled}
                      onChange={(picks_enabled) => update({ picks_enabled })}
                    />
                    {s.picks_enabled && (
                      <div className="max-w-xs">
                        <Select
                          label="Send picks at (local hour)"
                          value={String(s.picks_hour)}
                          onChange={(e) => update({ picks_hour: Number(e.target.value) })}
                        >
                          {Array.from({ length: 24 }, (_, h) => {
                            const ampm = h === 0 ? "12 AM" : h < 12 ? `${h} AM` : h === 12 ? "12 PM" : `${h - 12} PM`;
                            return (
                              <option key={h} value={String(h)}>
                                {String(h).padStart(2, "0")}:00 ({ampm})
                              </option>
                            );
                          })}
                        </Select>
                      </div>
                    )}
                    <p className="text-xs text-zinc-500 dark:text-zinc-400">
                      Commands in Telegram: <code>/picks</code>, <code>/status</code>, <code>/pause</code>, <code>/resume</code>, <code>/stop</code>.
                    </p>
                  </div>
                )}
              </div>
            )}
          </div>
        )}
        <Toggle
          label="Daily summary"
          hint="Sent once a day after 8 AM: new matches, applications waiting for you, and what was sent."
          checked={s.digest_enabled}
          onChange={(digest_enabled) => update({ digest_enabled })}
        />
        {save.error && <span className="text-xs text-red-500">{save.error}</span>}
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
    <Card
      title="Saved Form Answers"
      description="Answers you provided on application forms are remembered here so you never have to retype them."
      icon={<FileQuestion className="size-5 text-zinc-500" />}
    >
      {rows.length === 0 ? (
        <p className="text-xs text-zinc-400 italic">No saved answers yet. They appear as you complete application forms.</p>
      ) : (
        <ul className="divide-y divide-separator rounded-xl border border-separator bg-fill text-xs">
          {rows.map((r) => (
            <li key={r.id} className="flex items-start justify-between gap-3 p-3">
              <div className="flex-1 min-w-0">
                <p className="font-semibold text-zinc-900 dark:text-white">{r.question}</p>
                <p className="mt-0.5 text-zinc-600 dark:text-zinc-400">{r.answer}</p>
              </div>
              <button
                aria-label="Forget answer"
                className="rounded-lg p-1 text-zinc-400 hover:text-red-600"
                onClick={async () => {
                  await api(`/answers/${r.id}`, { method: "DELETE" });
                  setRows(rows.filter((x) => x.id !== r.id));
                }}
              >
                <Trash2 className="size-3.5" />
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
  const { refresh } = useAuth();
  const version = useExtensionVersion();
  const [tokens, setTokens] = useState<Token[] | null>(null);
  const [fresh, setFresh] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [connectedAs, setConnectedAs] = useState<string | null>(null);
  const [byHand, setByHand] = useState(false);
  const create = useAction();
  const connect = useAction();
  const reload = () => api<Token[]>("/tokens").then(setTokens);

  useEffect(() => {
    void reload();
  }, []);
  if (!tokens) return null;

  const newToken = (name: string) => api<Token & { token: string }>("/tokens", { json: { name } });

  return (
    <Card
      title="Browser extension"
      description="Free. On Greenhouse, Lever and Ashby forms it types your prepared answers and attaches your tailored resume in one click, so forms with CAPTCHAs take seconds. It also saves your LeetCode stats to Practice. You always press Submit yourself."
      icon={<Puzzle className="size-5 text-zinc-500" />}
    >
      <div className="flex flex-col gap-4 text-xs leading-relaxed">
        {version ? (
          <div className="flex flex-col gap-3">
            <p className="text-[13px] text-label">
              <Check className="mr-1 inline size-4 text-emerald-500" />
              The extension is installed (version {version}).{" "}
              {connectedAs === null && "Connect it to your account:"}
            </p>
            {connectedAs !== null ? (
              <Alert tone="success">
                Connected{connectedAs ? ` as ${connectedAs}` : ""}. Open any application form from FindIntern and click
                the FindIntern icon → Fill this form.
              </Alert>
            ) : (
              <Button
                className="w-fit"
                loading={connect.pending}
                icon={<Puzzle className="size-4" />}
                onClick={() =>
                  connect
                    .run(async () => {
                      const t = await newToken("Browser extension");
                      try {
                        return await connectExtension(t.token);
                      } catch (err) {
                        await api(`/tokens/${t.id}`, { method: "DELETE" }); // don't leave an unused token
                        throw err;
                      }
                    })
                    .then(async (email) => {
                      if (email === undefined) return;
                      setConnectedAs(email);
                      await Promise.all([reload(), refresh()]);
                    })
                }
              >
                Connect the extension
              </Button>
            )}
            {connect.error && <Alert tone="error">{connect.error}</Alert>}
          </div>
        ) : (
          <ExtensionInstallSteps
            connectStep={
              <>
                Come back here and <strong className="text-label">reload this page</strong>. A{" "}
                <strong className="text-label">Connect the extension</strong> button appears: press it and you&apos;re done.
              </>
            }
          />
        )}

        <button
          type="button"
          className="w-fit text-xs text-label-3 underline hover:text-label"
          onClick={() => setByHand((v) => !v)}
        >
          {byHand ? "Hide" : "Connect by hand instead (another browser or address)"}
        </button>

        {byHand && (
          <div className="flex flex-col gap-3">
            <p className="text-label-2">
              Generate a token, click the FindIntern icon, enter this address (
              {typeof window !== "undefined" ? window.location.origin : ""}) and paste the token.
            </p>
            {fresh && (
              <Alert tone="success">
                <p className="font-semibold">Copy your extension token now (it will not be shown again):</p>
                <div className="mt-2 flex items-center gap-2">
                  <code className="flex-1 overflow-x-auto rounded-lg border border-emerald-500/30 glass p-2 font-mono text-[11px]">
                    {fresh}
                  </code>
                  <Button
                    size="sm"
                    variant="secondary"
                    icon={copied ? <Check className="size-3 text-emerald-500" /> : <Copy className="size-3" />}
                    onClick={() => {
                      void navigator.clipboard.writeText(fresh);
                      setCopied(true);
                      setTimeout(() => setCopied(false), 2000);
                    }}
                  >
                    {copied ? "Copied" : "Copy"}
                  </Button>
                </div>
              </Alert>
            )}
            {create.error && <Alert tone="error">{create.error}</Alert>}
            <Button
              size="sm"
              className="w-fit"
              variant="secondary"
              loading={create.pending}
              icon={<Key className="size-3.5" />}
              onClick={async () => {
                const t = await create.run(() => newToken("Browser extension"));
                if (t) {
                  setFresh(t.token);
                  await Promise.all([reload(), refresh()]);
                }
              }}
            >
              Generate extension token
            </Button>
          </div>
        )}

        {tokens.length > 0 && (
          <ul className="divide-y divide-separator rounded-xl border border-separator bg-fill text-xs">
            {tokens.map((t) => (
              <li key={t.id} className="flex items-center justify-between gap-3 p-3">
                <code className="font-mono text-zinc-700 dark:text-zinc-300">{t.prefix}…</code>
                <span className="text-zinc-400">
                  {t.last_used_at ? `Last used ${new Date(t.last_used_at).toLocaleDateString()}` : "Never used"}
                </span>
                <button
                  aria-label="Revoke token"
                  className="rounded-lg p-1 text-zinc-400 hover:text-red-600"
                  onClick={async () => {
                    await api(`/tokens/${t.id}`, { method: "DELETE" });
                    await Promise.all([reload(), refresh()]);
                  }}
                >
                  <Trash2 className="size-3.5" />
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Card>
  );
}
