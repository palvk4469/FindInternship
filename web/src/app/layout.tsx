import type { Metadata, Viewport } from "next";
import { Geist_Mono, Inter } from "next/font/google";
import "./globals.css";

// The system font (SF Pro on Apple devices) comes first in --font-sans; Inter is the closest
// match everywhere else.
const inter = Inter({
  variable: "--font-inter",
  subsets: ["latin"],
});

// Only a few code-like labels use the mono font, so it isn't preloaded on every page.
const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
  preload: false,
});

const siteUrl = process.env.NEXT_PUBLIC_APP_URL ?? process.env.APP_URL ?? "http://localhost:3000";

export const metadata: Metadata = {
  metadataBase: new URL(siteUrl),
  title: { default: "FindIntern", template: "%s · FindIntern" },
  description:
    "FindIntern checks job sites for you, shows the internships, fresher jobs and experienced roles that fit, and prepares your resume and cover letter for each one. Free and open source.",
  openGraph: {
    siteName: "FindIntern",
    title: "FindIntern — Find internships you can actually get",
    description:
      "Find internships, fresher jobs and roles at your experience level, and see how much work each is to apply for. Your resume and answers come ready from confirmed facts only. You decide what gets sent.",
    type: "website",
  },
  twitter: {
    card: "summary_large_image",
    title: "FindIntern — Find internships you can actually get",
    description:
      "Open-source internship and fresher job finder: merges duplicates, flags scams, tailors resumes from confirmed facts only, and prepares applications.",
  },
  // Opened from the home screen (see manifest.ts), it runs full screen like an app.
  appleWebApp: { capable: true, title: "FindIntern", statusBarStyle: "default" },
};

export const viewport: Viewport = {
  themeColor: "#f2f2f7", // light by default; the theme toggle switches it
  viewportFit: "cover",
};

// Light unless the visitor picked dark with the toggle.
const THEME_INIT = `try{var d=localStorage.getItem('fi_theme')==='dark';document.documentElement.classList.toggle('dark',d);document.documentElement.style.colorScheme=d?'dark':'light';}catch(e){}`;

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      suppressHydrationWarning
      className={`${inter.variable} ${geistMono.variable} h-full antialiased`}
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_INIT }} />
      </head>
      <body className="min-h-full flex flex-col">{children}</body>
    </html>
  );
}
