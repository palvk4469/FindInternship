import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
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

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col">{children}</body>
    </html>
  );
}
