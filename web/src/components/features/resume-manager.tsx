"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  Edit3,
  ExternalLink,
  FileText,
  Sparkles,
  Trash2,
  UploadCloud,
} from "lucide-react";

import { Alert, Badge, Button, Card } from "@/components/ui";
import { ApiError, api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Resume } from "@/lib/types";

const STATUS: Record<Resume["status"], { label: string; tone: "neutral" | "success" | "warning" | "error" }> = {
  uploaded: { label: "Uploaded", tone: "neutral" },
  extracted: { label: "Processed", tone: "success" },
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
    setBusy(resume.id);
    try {
      try {
        await api(`/resumes/${resume.id}/extract`, { method: "POST" });
      } catch (err) {
        if (!(err instanceof ApiError) || err.status !== 502) throw err;
        await api(`/resumes/${resume.id}/extract`, { method: "POST", query: { method: "basic" } });
        setMessage({
          tone: "warning",
          text: `The AI couldn't parse “${resume.label}” completely; basic extraction was used. Please review your facts carefully.`,
        });
      }
      await api(`/resumes/${resume.id}/merge`, { method: "POST" });
      setMessage((m) => m ?? {
        tone: "success",
        text: `Successfully parsed and merged “${resume.label}” into your facts. Review them below before confirming.`,
      });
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
    const label = window.prompt("Name this resume version (e.g. “Backend SDE”, “Full Stack”, “Data Science”)", resume.label)?.trim();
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
      title="Resume Versions"
      description="Upload your existing resumes. FindIntern selects the most relevant base version for each job and tailors it using your confirmed facts."
      icon={<FileText className="size-5 text-zinc-500" />}
    >
      <div className="flex flex-col gap-4">
        {message && <Alert tone={message.tone}>{message.text}</Alert>}

        {/* Drag and Drop Zone */}
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            void upload(e.dataTransfer.files);
          }}
          className={`flex flex-col items-center justify-center gap-3 rounded-2xl border-2 border-dashed px-6 py-10 text-center transition-all ${
            dragging
              ? "border-emerald-500 bg-emerald-50/50 dark:bg-emerald-950/20"
              : "border-zinc-200/90 bg-zinc-50/50 hover:border-zinc-300 dark:border-zinc-800 dark:bg-zinc-900/30 dark:hover:border-zinc-700"
          }`}
        >
          <div className="flex size-12 items-center justify-center rounded-2xl bg-white shadow-xs dark:bg-zinc-800">
            <UploadCloud className="size-6 text-zinc-600 dark:text-zinc-300" />
          </div>
          <div>
            <p className="text-sm font-semibold text-zinc-800 dark:text-zinc-200">
              Drag and drop PDF resumes here
            </p>
            <p className="mt-1 text-xs text-zinc-400">
              Text-based PDF files up to 5 MB each
            </p>
          </div>
          <input
            ref={fileInput}
            type="file"
            accept="application/pdf,.pdf"
            multiple
            hidden
            onChange={(e) => void upload(e.target.files)}
          />
          <Button
            type="button"
            size="sm"
            variant="secondary"
            loading={busy === "upload"}
            onClick={() => fileInput.current?.click()}
          >
            Choose PDF files
          </Button>
        </div>

        {/* Resumes List */}
        {resumes && resumes.length > 0 && (
          <ul className="divide-y divide-zinc-100 rounded-2xl border border-zinc-200/80 bg-white dark:divide-zinc-800/80 dark:border-zinc-800 dark:bg-zinc-900/50">
            {resumes.map((r) => (
              <li
                key={r.id}
                className="flex flex-wrap items-center justify-between gap-3 p-4 transition-colors hover:bg-zinc-50/50 dark:hover:bg-zinc-800/20"
              >
                <div className="flex min-w-0 items-center gap-3">
                  <div className="flex size-9 shrink-0 items-center justify-center rounded-xl bg-zinc-100 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300">
                    <FileText className="size-4" />
                  </div>
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="truncate font-semibold text-sm text-zinc-900 dark:text-white">
                        {r.label}
                      </span>
                      <Badge tone={STATUS[r.status].tone}>
                        {STATUS[r.status].label}
                      </Badge>
                    </div>
                    <div className="truncate text-xs text-zinc-400 mt-0.5">
                      {r.filename} · {r.page_count} page{r.page_count === 1 ? "" : "s"} · {Math.ceil(r.size_bytes / 1024)} KB
                    </div>
                    {r.error && (
                      <div className="mt-1 text-xs text-amber-600 dark:text-amber-400">
                        {r.error}
                      </div>
                    )}
                  </div>
                </div>

                <div className="flex items-center gap-1.5">
                  <a
                    className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-medium text-zinc-600 hover:bg-zinc-100 dark:text-zinc-400 dark:hover:bg-zinc-800"
                    href={`/api/resumes/${r.id}/file`}
                    target="_blank"
                    rel="noreferrer"
                  >
                    <span>View</span>
                    <ExternalLink className="size-3" />
                  </a>

                  <button
                    type="button"
                    onClick={() => rename(r)}
                    aria-label="Rename"
                    className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-medium text-zinc-600 hover:bg-zinc-100 dark:text-zinc-400 dark:hover:bg-zinc-800"
                  >
                    <Edit3 className="size-3" />
                    <span>Rename</span>
                  </button>

                  {r.status !== "needs_review" && (
                    <Button
                      size="sm"
                      variant="secondary"
                      loading={busy === r.id}
                      icon={<Sparkles className="size-3.5 text-indigo-500" />}
                      onClick={() => {
                        setMessage(null);
                        process(r).catch((err) =>
                          setMessage({ tone: "error", text: errorMessage(err) }),
                        );
                      }}
                    >
                      {r.has_extraction ? "Re-read" : "Read & add"}
                    </Button>
                  )}

                  <button
                    type="button"
                    onClick={() => remove(r)}
                    aria-label="Delete resume"
                    className="rounded-lg p-1.5 text-zinc-400 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-950/40"
                  >
                    <Trash2 className="size-4" />
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Card>
  );
}
