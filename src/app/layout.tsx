import type { Metadata, Viewport } from "next";
import localFont from "next/font/local";
import "./globals.css";
import { AuthProvider } from "@/components/auth/AuthProvider";
import { Providers } from "@/components/providers";

// Atkinson Hyperlegible was drawn by the Braille Institute for readers with
// low vision: distinct letterforms (I l 1, O 0) matter when a student is
// reading a question against the clock. Source Serif 4 gives titles the
// voice of a printed paper.
//
// The files are bundled from src/app/fonts (SIL OFL) so builds never depend
// on reaching Google Fonts; CI builds failed intermittently on that download.
const uiFont = localFont({
  src: "./fonts/atkinson-hyperlegible-next-latin-wght.woff2",
  weight: "200 800",
  display: "swap",
  variable: "--font-ui",
});

const serifFont = localFont({
  src: "./fonts/source-serif-4-latin-wght.woff2",
  weight: "200 900",
  display: "swap",
  variable: "--font-source-serif",
});

const codeFont = localFont({
  src: "./fonts/atkinson-hyperlegible-mono-latin-wght.woff2",
  weight: "200 800",
  display: "swap",
  variable: "--font-code",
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

// Matches --background for each theme so mobile browser chrome blends in.
export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: dark)", color: "#151412" },
    { media: "(prefers-color-scheme: light)", color: "#f3efe6" },
  ],
  colorScheme: "dark light",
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
