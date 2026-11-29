import type { Metadata } from "next";
import Link from "next/link";
import { BrandMark } from "@/components/brand/BrandMark";
import { AttemptPreview } from "@/components/landing/AttemptPreview";
import { LandingHeaderActions, LandingHeroActions } from "@/components/landing/LandingHeaderActions";

export const metadata: Metadata = {
  title: { absolute: "ExamArena: online exams for schools" },
};

const roles = [
  {
    role: "Teachers",
    lead: "Build the paper, then mark it.",
    points: [
      "Sections, marks and negative marking per question, section or exam.",
      "Reuse questions from your bank, import a paper from a file, or ask for AI drafts you edit before use.",
      "Objective answers mark themselves. Written answers come with a rubric and an AI suggestion you accept or change.",
    ],
  },
  {
    role: "Students",
    lead: "Sit the exam without worrying about the screen.",
    points: [
      "A clear clock, a numbered map of every question, and a flag for the ones to come back to.",
      "Every answer is saved as you go. If the connection drops, it is kept on your device and sent when you are back.",
      "See your marks and feedback once your teacher releases the results.",
    ],
  },
  {
    role: "Principals",
    lead: "See the whole school, class by class.",
    points: [
      "Create your school or join one, then approve the teachers who apply.",
      "Set up classes and share a join code with each one.",
      "Compare averages, pass rates and marking progress across classes.",
    ],
  },
];

const rules = [
  { term: "The clock", detail: "Counts down in the corner. It turns amber with five minutes left and red in the last minute. At zero, the paper is submitted for you." },
  { term: "Saving", detail: "Answers save in the background and the header always says when they last did." },
  { term: "Staying on the page", detail: "The exam runs full screen. Leaving it or switching tabs is noted as a warning; after three, the exam is submitted." },
  { term: "Before you submit", detail: "A summary shows what is answered, unanswered and flagged, so nothing is handed in by accident." },
];

export default function HomePage() {
  return (
    <div className="flex min-h-screen flex-col bg-background">
      <header className="border-b border-border">
        <nav className="mx-auto flex h-16 w-full max-w-6xl items-center justify-between px-4 md:px-8" aria-label="Site">
          <BrandMark />
          <LandingHeaderActions />
        </nav>
      </header>

      <main className="flex-1">
        <section className="mx-auto grid w-full max-w-6xl items-center gap-12 px-4 py-14 md:px-8 lg:min-h-[calc(100svh-4rem)] lg:grid-cols-[minmax(0,1fr)_minmax(0,1.05fr)] lg:py-16">
          <div className="max-w-xl">
            <h1 className="text-[2.5rem] leading-[1.08] text-foreground md:text-[3.25rem]">
              Set, sit and mark school exams in one place.
            </h1>
            <p className="mt-5 max-w-[34rem] text-lg leading-relaxed text-muted-foreground">
              ExamArena gives your school an exam room online. Teachers build papers and mark them,
              students sit timed exams that save every answer, and principals see results by class.
            </p>
            <div className="mt-8">
              <LandingHeroActions />
            </div>
            <p className="mt-6 text-sm text-muted-foreground">
              For principals, teachers and students. Each person signs up with their own role.
            </p>
          </div>
          <AttemptPreview className="w-full" />
        </section>

        <section className="border-t border-border bg-card" aria-labelledby="roles-title">
          <div className="mx-auto w-full max-w-6xl px-4 py-16 md:px-8 md:py-20">
            <h2 id="roles-title" className="section-title max-w-xl text-[1.75rem] md:text-[2rem]">
              One platform, three jobs.
            </h2>
            <div className="mt-10 divide-y divide-border border-y border-border">
              {roles.map((r) => (
                <div key={r.role} className="grid gap-4 py-8 md:grid-cols-[12rem_minmax(0,1fr)] md:gap-10">
                  <div>
                    <h3 className="font-heading text-xl font-semibold text-foreground">{r.role}</h3>
                    <p className="mt-1 text-sm text-muted-foreground">{r.lead}</p>
                  </div>
                  <ul className="grid gap-x-10 gap-y-3 text-[0.9375rem] leading-relaxed text-foreground md:grid-cols-3">
                    {r.points.map((p) => (
                      <li key={p}>{p}</li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section className="border-t border-border" aria-labelledby="rules-title">
          <div className="mx-auto grid w-full max-w-6xl gap-10 px-4 py-16 md:px-8 md:py-20 lg:grid-cols-[minmax(0,0.8fr)_minmax(0,1.2fr)]">
            <div>
              <h2 id="rules-title" className="section-title text-[1.75rem] md:text-[2rem]">
                Exam conditions, stated plainly.
              </h2>
              <p className="mt-4 max-w-md text-[0.9375rem] leading-relaxed text-muted-foreground">
                Students read these rules before they start, the same way they would on the front
                page of a printed paper.
              </p>
            </div>
            <dl className="divide-y divide-border rounded-lg border border-border bg-card">
              {rules.map((r) => (
                <div key={r.term} className="grid gap-1 px-5 py-4 sm:grid-cols-[10rem_minmax(0,1fr)] sm:gap-6">
                  <dt className="text-sm font-semibold text-foreground">{r.term}</dt>
                  <dd className="text-sm leading-relaxed text-muted-foreground">{r.detail}</dd>
                </div>
              ))}
            </dl>
          </div>
        </section>
      </main>

      <footer className="border-t border-border">
        <div className="mx-auto flex w-full max-w-6xl flex-col gap-3 px-4 py-6 text-sm text-muted-foreground sm:flex-row sm:items-center sm:justify-between md:px-8">
          <p>© {new Date().getFullYear()} ExamArena</p>
          <nav aria-label="Footer" className="flex gap-5">
            <Link href="/login" className="hover:text-foreground">Sign in</Link>
            <Link href="/signup" className="hover:text-foreground">Create an account</Link>
          </nav>
        </div>
      </footer>
    </div>
  );
}
