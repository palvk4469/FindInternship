"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { Alert, Badge, Button, Card } from "@/components/ui";
import { ApiError, api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Resume } from "@/lib/types";

const STATUS: Record<Resume["status"], { label: string; tone: "neutral" | "success" | "warning" | "error" }> = {
  uploaded: { label: "Uploaded", tone: "neutral" },
  extracted: { label: "Read", tone: "success" },
  needs_review: { label: "Needs attention", tone: "warning" },
  failed: { label: "Failed", tone: "error" },
};

export function ResumeManager({ onChange }: { onChange?: () => void }) {
  const { refresh } = useAuth();
  const [resumes, setResumes] = useState<Resume[] | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState<{ tone: "success" | "error" | "warning"; text: string } | null>(null);
  const [dragging, setDragging] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);

  const reload = useCallback(async () => setResumes(await api<Resume[]>("/resumes")), []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void reload().catch((err) => setMessage({ tone: "error", text: errorMessage(err) }));
  }, [reload]);

  async function process(resume: Resume) {
    // Read the resume (AI if configured, falls back to basic), then add it to the profile.
    setBusy(resume.id);
    try {
      try {
        await api(`/resumes/${resume.id}/extract`, { method: "POST" });
      } catch (err) {
        if (!(err instanceof ApiError) || err.status !== 502) throw err;
        await api(`/resumes/${resume.id}/extract`, { method: "POST", query: { method: "basic" } });
        setMessage({ tone: "warning", text: `The AI couldn't read “${resume.label}”, so we used basic extraction. Check your profile carefully.` });
      }
      await api(`/resumes/${resume.id}/merge`, { method: "POST" });
      setMessage((m) => m ?? { tone: "success", text: `Added “${resume.label}” to your profile. Review it below before FindIntern uses it.` });
    } finally {
      setBusy(null);
      await reload();
      await refresh();
      onChange?.();
    }
  }

  async function upload(files: FileList | null) {
    if (!files?.length) return;
    setMessage(null);
    for (const file of Array.from(files)) {
      const form = new FormData();
      form.append("file", file);
      setBusy("upload");
      try {
        const resume = await api<Resume>("/resumes", { form });
        await reload();
        if (resume.status === "needs_review") {
          setMessage({ tone: "warning", text: resume.error });
        } else {
          await process(resume);
        }
      } catch (err) {
        setMessage({ tone: "error", text: `${file.name}: ${errorMessage(err)}` });
      } finally {
        setBusy(null);
      }
    }
    await refresh();
    if (fileInput.current) fileInput.current.value = "";
  }

  async function rename(resume: Resume) {
    const label = window.prompt("Name this resume (e.g. “Backend”, “ML”, “Frontend”)", resume.label)?.trim();
    if (!label || label === resume.label) return;
    await api(`/resumes/${resume.id}`, { method: "PATCH", json: { label } }).catch((err) =>
      setMessage({ tone: "error", text: errorMessage(err) }),
    );
    await reload();
  }

  async function remove(resume: Resume) {
    if (!window.confirm(`Delete “${resume.label}”? Facts already added to your profile stay there.`)) return;
    await api(`/resumes/${resume.id}`, { method: "DELETE" });
    await reload();
    await refresh();
    onChange?.();
  }

  return (
    <Card
      title="Your resumes"
      description="Upload every version you have (backend, frontend, ML…). FindIntern picks the best one for each job."
    >
      <div className="flex flex-col gap-4">
        {message && <Alert tone={message.tone}>{message.text}</Alert>}
        <div
          onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => { e.preventDefault(); setDragging(false); void upload(e.dataTransfer.files); }}
          className={`flex flex-col items-center gap-2 rounded-xl border-2 border-dashed px-4 py-8 text-center transition ${
            dragging ? "border-blue-500 bg-blue-50 dark:bg-blue-950" : "border-zinc-300 dark:border-zinc-700"
          }`}
        >
          <p className="text-sm">Drop PDF resumes here</p>
          <p className="text-xs text-zinc-500">Text-based PDFs, up to 5 MB each</p>
          <input ref={fileInput} type="file" accept="application/pdf,.pdf" multiple hidden onChange={(e) => void upload(e.target.files)} />
          <Button type="button" variant="secondary" loading={busy === "upload"} onClick={() => fileInput.current?.click()}>
            Choose files
          </Button>
        </div>
        {resumes && resumes.length > 0 && (
          <ul className="divide-y divide-zinc-200 rounded-xl border border-zinc-200 dark:divide-zinc-800 dark:border-zinc-800">
            {resumes.map((r) => (
              <li key={r.id} className="flex flex-wrap items-center gap-3 px-4 py-3">
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <span className="truncate font-medium">{r.label}</span>
                    <Badge tone={STATUS[r.status].tone}>{STATUS[r.status].label}</Badge>
                  </div>
                  <div className="truncate text-xs text-zinc-500">
                    {r.filename} · {r.page_count} page{r.page_count === 1 ? "" : "s"} · {Math.ceil(r.size_bytes / 1024)} KB
                  </div>
                  {r.error && <div className="mt-1 text-xs text-amber-700 dark:text-amber-400">{r.error}</div>}
                </div>
                <a className="text-sm text-zinc-600 underline dark:text-zinc-400" href={`/api/resumes/${r.id}/file`} target="_blank" rel="noreferrer">View</a>
                <Button variant="ghost" onClick={() => rename(r)}>Rename</Button>
                {r.status !== "needs_review" && (
                  <Button variant="secondary" loading={busy === r.id} onClick={() => process(r).catch((err) => setMessage({ tone: "error", text: errorMessage(err) }))}>
                    {r.has_extraction ? "Re-read" : "Read & add"}
                  </Button>
                )}
                <Button variant="ghost" className="text-red-600" onClick={() => remove(r)}>Delete</Button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Card>
  );
}
