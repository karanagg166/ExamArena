import type { Metadata } from "next";
import {
  Atkinson_Hyperlegible_Mono,
  Atkinson_Hyperlegible_Next,
  Source_Serif_4,
} from "next/font/google";
import "./globals.css";
import { AuthProvider } from "@/components/auth/AuthProvider";
import { Providers } from "@/components/providers";

// Atkinson Hyperlegible was drawn by the Braille Institute for readers with
// low vision: distinct letterforms (I l 1, O 0) matter when a student is
// reading a question against the clock. Source Serif 4 gives titles the
// voice of a printed paper.
const uiFont = Atkinson_Hyperlegible_Next({
  variable: "--font-ui",
  subsets: ["latin"],
  display: "swap",
});

const serifFont = Source_Serif_4({
  variable: "--font-source-serif",
  subsets: ["latin"],
  weight: ["600"],
  display: "swap",
});

const codeFont = Atkinson_Hyperlegible_Mono({
  variable: "--font-code",
  subsets: ["latin"],
  weight: ["400", "600"],
  display: "swap",
});

export const metadata: Metadata = {
  metadataBase: new URL("https://exam-arena-mu.vercel.app"),
  title: {
    default: "ExamArena: online exams for schools",
    template: "%s · ExamArena",
  },
  description:
    "Set, sit and mark school exams online. Teachers build papers and grade with rubrics, students sit timed exams with autosave, principals see results across classes.",
  keywords: ["exam", "education", "school", "testing", "assessment"],
  icons: {
    icon: "/icon.svg",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      suppressHydrationWarning
      className={`${uiFont.variable} ${serifFont.variable} ${codeFont.variable}`}
    >
      <body
        className="min-h-screen antialiased"
      >
        <Providers>
          <AuthProvider>{children}</AuthProvider>
        </Providers>
      </body>
    </html>
  );
}
