"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Download, KeyRound, LogOut, ShieldAlert, Trash2 } from "lucide-react";

import { Alert, Button, Card, Input, useAction } from "@/components/ui";
import { api } from "@/lib/api";
import { PENDING_EMAIL_KEY, useAuth } from "@/lib/auth";
import type { Message } from "@/lib/types";

export function AccountPanel() {
  const router = useRouter();
  const { user } = useAuth();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [deletePassword, setDeletePassword] = useState("");
  const change = useAction();
  const del = useAction();
  const everywhere = useAction();
  const exporting = useAction();
  const forgot = useAction();

  /** No current password? Email a reset code; resetting keeps this browser signed in. */
  async function resetByEmail() {
    if (!user) return;
    const sent = await forgot.run(() => api("/auth/password/forgot", { json: { email: user.email } }));
    if (sent !== undefined) {
      sessionStorage.setItem(PENDING_EMAIL_KEY, user.email.trim().toLowerCase());
      router.push("/reset");
    }
  }

  const forgotLink = (
    <button
      type="button"
      onClick={resetByEmail}
      disabled={forgot.pending}
      className="text-[13px] font-medium text-tint hover:underline disabled:opacity-60"
    >
      {forgot.pending ? "Sending a code…" : "Forgot your password? Get a reset code by email"}
    </button>
  );

  async function exportData() {
    const data = await exporting.run(() => api<unknown>("/account/export"));
    if (data === undefined) return;
    const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: "findintern-export.json" });
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <Card
      title="Security &amp; Account Management"
      description="Update your credentials, export your profile data, or manage your active sessions."
      icon={<KeyRound className="size-5 text-zinc-500" />}
    >
      <div className="flex flex-col gap-8">
        {/* Change Password Form */}
        <form
          className="grid gap-4 sm:grid-cols-2"
          onSubmit={async (e) => {
            e.preventDefault();
            const ok = await change.run(
              () => api<Message>("/auth/password/change", { json: { current_password: current, new_password: next } }),
              (r) => r.message,
            );
            if (ok) {
              setCurrent("");
              setNext("");
            }
          }}
        >
          <Input
            label="Current password"
            type="password"
            autoComplete="current-password"
            required
            value={current}
            onChange={(e) => setCurrent(e.target.value)}
          />
          <Input
            label="New password"
            type="password"
            autoComplete="new-password"
            minLength={8}
            required
            hint="At least 8 characters"
            value={next}
            onChange={(e) => setNext(e.target.value)}
          />
          {change.error && (
            <div className="sm:col-span-2">
              <Alert tone="error">{change.error}</Alert>
            </div>
          )}
          {change.success && (
            <div className="sm:col-span-2">
              <Alert tone="success">{change.success}</Alert>
            </div>
          )}
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2 sm:col-span-2">
            <Button type="submit" variant="secondary" loading={change.pending}>
              Update password
            </Button>
            {forgotLink}
          </div>
          {forgot.error && (
            <div className="sm:col-span-2">
              <Alert tone="error">{forgot.error}</Alert>
            </div>
          )}
        </form>

        {/* Data & Sessions */}
        <div className="flex flex-wrap items-center gap-3 border-t border-separator pt-6">
          <Button
            variant="secondary"
            loading={exporting.pending}
            onClick={exportData}
            icon={<Download className="size-4" />}
          >
            Export All Data (JSON)
          </Button>
          <Button
            variant="secondary"
            loading={everywhere.pending}
            icon={<LogOut className="size-4" />}
            onClick={async () => {
              await everywhere.run(() => api("/auth/logout-all", { method: "POST" }));
              router.replace("/login");
            }}
          >
            Log out on all devices
          </Button>
        </div>

        {exporting.error && <Alert tone="error">{exporting.error}</Alert>}

        {/* Danger Zone: Delete Account */}
        <form
          className="flex flex-col gap-3 rounded-2xl border border-red-200/80 bg-red-50/20 p-5 dark:border-red-900/60 dark:bg-red-950/10"
          onSubmit={async (e) => {
            e.preventDefault();
            if (!window.confirm("Permanently delete your account, resumes, and all application history? This action cannot be undone.")) {
              return;
            }
            const deleted = await del.run(async () => {
              await api("/account", { method: "DELETE", json: { password: deletePassword } });
              return true;
            });
            if (deleted) router.replace("/");
          }}
        >
          <div className="flex items-center gap-2 text-red-700 dark:text-red-400">
            <ShieldAlert className="size-5 shrink-0" />
            <h3 className="font-semibold text-sm">Danger Zone: Delete Account</h3>
          </div>
          <p className="text-xs text-zinc-500 leading-relaxed">
            Permanently destroys your user account, stored resumes, verified facts, and application history on this server.
          </p>
          <div className="max-w-sm">
            <Input
              label="Confirm password"
              type="password"
              required
              placeholder="Enter password to confirm"
              value={deletePassword}
              onChange={(e) => setDeletePassword(e.target.value)}
            />
          </div>
          <div>{forgotLink}</div>
          {del.error && <Alert tone="error">{del.error}</Alert>}
          <div className="pt-1">
            <Button
              type="submit"
              variant="danger"
              size="sm"
              loading={del.pending}
              icon={<Trash2 className="size-3.5" />}
            >
              Permanently delete account
            </Button>
          </div>
        </form>
      </div>
    </Card>
  );
}
