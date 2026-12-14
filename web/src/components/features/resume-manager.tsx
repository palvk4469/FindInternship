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

import { ByoAiBanner } from "@/components/features/byo-ai-banner";
import { Alert, Badge, Button, Card } from "@/components/ui";
import { ApiError, api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Resume } from "@/lib/types";

const STATUS: Record<Resume["status"], { label: string; tone: "neutral" | "success" | "warning" | "error" }> = {
  uploaded: { label: "Uploaded", tone: "neutral" },
  reading: { label: "Reading scan…", tone: "neutral" },
  extracted: { label: "Processed", tone: "success" },
  needs_review: { label: "Needs attention", tone: "warning" },
  failed: { label: "Failed", tone: "error" },
};

export function ResumeManager({ onChange }: { onChange?: () => void }) {
  const { user, refresh } = useAuth();
  const aiReady = !!user?.onboarding.llm;
  const confirmed = !!user?.onboarding.facts_confirmed;
  const tried = useRef(new Set<string>());
  const [resumes, setResumes] = useState<Resume[] | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState<{ tone: "info" | "success" | "error" | "warning"; text: string } | null>(null);
  const [dragging, setDragging] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);

  const reload = useCallback(async () => setResumes(await api<Resume[]>("/resumes")), []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void reload().catch((err) => setMessage({ tone: "error", text: errorMessage(err) }));
  }, [reload]);

  // A scanned resume is read on the server (about a minute). Check back until it's done, then
  // show the details it filled in.
  const reading = resumes?.filter((r) => r.status === "reading").map((r) => r.id).join(",") ?? "";
  useEffect(() => {
    if (!reading) return;
    const ids = reading.split(",");
    const timer = window.setInterval(async () => {
      const next = await api<Resume[]>("/resumes").catch(() => null);
      if (!next) return;
      setResumes(next);
      const done = next.filter((r) => ids.includes(r.id) && r.status !== "reading");
      if (!done.length) return;
      const read = done.find((r) => r.status === "extracted");
      setMessage(
        read
          ? { tone: "success", text: `Read your scanned resume “${read.label}” and filled in what it could. Check the details in the next steps.` }
          : { tone: "warning", text: done[0].error || "We couldn't read that scan. Upload a text-based PDF if you have one." },
      );
      await refresh();
      onChange?.();
    }, 5000);
    return () => window.clearInterval(timer);
  }, [reading, refresh, onChange]);

  async function process(resume: Resume, { automatic = false } = {}) {
    tried.current.add(resume.id);
    setBusy(resume.id);
    try {
      try {
        await api(`/resumes/${resume.id}/extract`, { method: "POST" });
      } catch (err) {
        if (!(err instanceof ApiError) || (err.status !== 502 && err.status !== 503)) throw err;
        const quota = err.status === 503 ? errorMessage(err) : "";
        if (automatic) {
          setMessage({
            tone: "warning",
            text: quota || `The AI couldn't read “${resume.label}” just now, so your details are unchanged. Use Re-read to try again.`,
          });
          return;
        }
        await api(`/resumes/${resume.id}/extract`, { method: "POST", query: { method: "basic" } });
        setMessage({
          tone: "warning",
          text: quota
            ? `${quota} “${resume.label}” was read without AI, so please check the details carefully.`
            : `The AI couldn't read “${resume.label}”, so FindIntern read it without AI. Please check the details carefully.`,
        });
      }
      await api(`/resumes/${resume.id}/merge`, { method: "POST" });
      setMessage((m) => (m && m.tone !== "info") ? m : {
        tone: "success",
        text: aiReady
          ? `Read “${resume.label}” with AI and filled in your details, facts and preferences. Check them in the next steps.`
          : `Read “${resume.label}” and filled in what it could. Check it in the next steps, or add a free AI key for a more accurate read.`,
      });
    } finally {
      setBusy(null);
      await reload();
      await refresh();
      onChange?.();
    }
  }

  // Once an AI key is added, re-read anything read without AI, unless the facts are already
  // confirmed: re-reading would ask the student to confirm them again.
  useEffect(() => {
    if (!aiReady || confirmed || busy || !resumes) return;
    const stale = resumes.find((r) => r.extraction_method === "heuristic" && !tried.current.has(r.id));
    if (!stale) return;
    setMessage(null);
    process(stale, { automatic: true }).catch((err) =>
      setMessage({ tone: "error", text: errorMessage(err) }),
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [aiReady, confirmed, busy, resumes]);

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
        } else if (resume.status === "reading") {
          setMessage({
            tone: "success",
            text: `“${resume.label}” looks like a scan, so FindIntern is reading the pages. This takes about a minute; you can leave this page and it will carry on.`,
          });
        } else {
          setMessage({ tone: "info", text: `Got “${resume.label}”. Reading it now and filling in your details; this takes a few seconds.` });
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
    // Gone from the list on the tap; a failed delete puts it back.
    setResumes((list) => list?.filter((r) => r.id !== resume.id) ?? list);
    try {
      await api(`/resumes/${resume.id}`, { method: "DELETE" });
    } catch (err) {
      setMessage({ tone: "error", text: `“${resume.label}” wasn't deleted. ${errorMessage(err)}` });
    }
    await reload();
    await refresh();
    onChange?.();
  }

  return (
    <Card
      title="Your resumes"
      description="Upload a resume and FindIntern fills in your details, facts and job preferences from it. Add other versions too, and it picks the best one for each job."
      icon={<FileText className="size-5 text-zinc-500" />}
    >
      <div className="flex flex-col gap-4">
        {message && <Alert tone={message.tone}>{message.text}</Alert>}
        {message && /quota|API key|2 minutes/i.test(message.text) && <ByoAiBanner compact />}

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
              : "border-separator bg-fill hover:border-zinc-300 dark:hover:border-zinc-700"
          }`}
        >
          <div className="flex size-12 items-center justify-center rounded-2xl glass">
            <UploadCloud className="size-6 text-zinc-600 dark:text-zinc-300" />
          </div>
          <div>
            <p className="text-sm font-semibold text-zinc-800 dark:text-zinc-200">
              Drop your resume here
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
          <ul className="divide-y divide-zinc-100 rounded-2xl border glass dark:divide-zinc-800/80">
            {resumes.map((r) => (
              <li
                key={r.id}
                className="flex flex-wrap items-center justify-between gap-3 p-4 transition-colors hover:bg-fill"
              >
                <div className="flex min-w-0 items-center gap-3">
                  <div className="flex size-9 shrink-0 items-center justify-center rounded-xl bg-fill-strong text-zinc-600 dark:text-zinc-300">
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
                    className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-medium text-zinc-600 hover:bg-fill-strong dark:text-zinc-400"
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
                    className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-medium text-zinc-600 hover:bg-fill-strong dark:text-zinc-400"
                  >
                    <Edit3 className="size-3" />
                    <span>Rename</span>
                  </button>

                  {r.status !== "needs_review" && r.status !== "reading" && (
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
                      {r.extraction_method === "heuristic" && aiReady ? "Re-read with AI" : r.has_extraction ? "Re-read" : "Read & add"}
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
