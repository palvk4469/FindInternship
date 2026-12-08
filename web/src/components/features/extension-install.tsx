import { Download } from "lucide-react";

/** How to install the extension without a store: download, unzip, load it in developer mode. */
export function ExtensionInstallSteps({ connectStep }: { connectStep: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-3">
      <a
        href="/findintern-extension.zip"
        download
        className="pressable inline-flex h-9 w-fit items-center gap-2 rounded-full bg-tint px-4 text-[13px] font-semibold text-white hover:bg-tint-hover"
      >
        <Download className="size-4" />
        Download the extension
      </a>
      <ol className="list-decimal space-y-1.5 pl-5 text-[13px] leading-relaxed text-label-2">
        <li>
          Unzip the download. You get a folder called <strong className="text-label">findintern-extension</strong>. Keep it
          somewhere you won&apos;t delete it, such as Documents.
        </li>
        <li>
          In Chrome, Edge or Brave, paste <code className="rounded bg-fill-strong px-1">chrome://extensions</code> into the
          address bar and turn on <strong className="text-label">Developer mode</strong> (top right).
        </li>
        <li>
          Click <strong className="text-label">Load unpacked</strong> and choose the{" "}
          <strong className="text-label">findintern-extension</strong> folder. Pin the FindIntern icon from the
          puzzle-piece menu.
        </li>
        <li>{connectStep}</li>
      </ol>
      <p className="text-xs text-label-3">
        The browser shows it as a developer-mode extension because it isn&apos;t from a store. It runs only when you click
        it, and on FindIntern pages to connect. On Internshala it pastes your cover letter and saved answers into the form
        you opened. It never presses Submit for you.
      </p>
    </div>
  );
}
