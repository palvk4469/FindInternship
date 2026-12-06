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

export const metadata: Metadata = {
  title: { default: "FindIntern", template: "%s · FindIntern" },
  description:
    "FindIntern checks job sites for you, shows the internships that fit, and prepares your resume and cover letter for each one. Free and open source.",
  openGraph: {
    title: "FindIntern",
    description: "Find internships that fit and see how much work each is to apply for. Your resume and answers come ready, so applying takes a minute or two. You decide what gets sent.",
    type: "website",
  },
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#f2f2f7" },
    { media: "(prefers-color-scheme: dark)", color: "#000000" },
  ],
  viewportFit: "cover",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${inter.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col">{children}</body>
    </html>
  );
}
