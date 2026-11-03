"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { Alert, Button, Card, Input, useAction } from "@/components/ui";
import { api } from "@/lib/api";
import type { Message } from "@/lib/types";

export function AccountPanel() {
  const router = useRouter();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [deletePassword, setDeletePassword] = useState("");
  const change = useAction();
  const del = useAction();
  const everywhere = useAction();

  async function exportData() {
    const data = await api<unknown>("/account/export");
    const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: "findintern-export.json" });
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <Card title="Account">
      <div className="flex flex-col gap-8">
        <form
          className="grid gap-4 sm:grid-cols-2"
          onSubmit={async (e) => {
            e.preventDefault();
            const ok = await change.run(() => api<Message>("/auth/password/change", { json: { current_password: current, new_password: next } }), (r) => r.message);
            if (ok) { setCurrent(""); setNext(""); }
          }}
        >
          <Input label="Current password" type="password" autoComplete="current-password" required value={current} onChange={(e) => setCurrent(e.target.value)} />
          <Input label="New password" type="password" autoComplete="new-password" minLength={8} required value={next} onChange={(e) => setNext(e.target.value)} />
          {change.error && <div className="sm:col-span-2"><Alert tone="error">{change.error}</Alert></div>}
          {change.success && <div className="sm:col-span-2"><Alert tone="success">{change.success}</Alert></div>}
          <Button type="submit" variant="secondary" className="w-fit" loading={change.pending}>Change password</Button>
        </form>

        <div className="flex flex-wrap gap-3">
          <Button variant="secondary" onClick={exportData}>Download my data</Button>
          <Button
            variant="secondary"
            loading={everywhere.pending}
            onClick={async () => {
              await everywhere.run(() => api("/auth/logout-all", { method: "POST" }));
              router.replace("/login");
            }}
          >
            Log out on all devices
          </Button>
        </div>

        <form
          className="flex flex-col gap-3 rounded-xl border border-red-200 p-4 dark:border-red-900"
          onSubmit={async (e) => {
            e.preventDefault();
            if (!window.confirm("Delete your account, resumes and history permanently? This can't be undone.")) return;
            const deleted = await del.run(async () => {
              await api("/account", { method: "DELETE", json: { password: deletePassword } });
              return true;
            });
            if (deleted) router.replace("/");
          }}
        >
          <h3 className="font-medium text-red-700 dark:text-red-400">Delete account</h3>
          <p className="text-sm text-zinc-500">Removes everything FindIntern stores about you, including resumes and application history.</p>
          <Input label="Confirm with your password" type="password" required value={deletePassword} onChange={(e) => setDeletePassword(e.target.value)} />
          {del.error && <Alert tone="error">{del.error}</Alert>}
          <Button type="submit" variant="danger" className="w-fit" loading={del.pending}>Delete my account</Button>
        </form>
      </div>
    </Card>
  );
}
