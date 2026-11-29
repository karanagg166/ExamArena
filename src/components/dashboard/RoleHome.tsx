"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ChevronRight, Info } from "lucide-react";
import { Button } from "@/components/ui/button";
import { homePlan, type HomeContext, type HomeRole } from "@/components/dashboard/home-config";

interface RoleHomeProps {
  role: HomeRole;
  name?: string | null;
  schoolName?: string | null;
  context: HomeContext;
}

function useGreeting() {
  // Decided after mount so server and client render the same first frame.
  const [greeting, setGreeting] = useState("Hello");
  useEffect(() => {
    const h = new Date().getHours();
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setGreeting(h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening");
  }, []);
  return greeting;
}

/** The home page for every role: who you are, what needs doing, where things are. */
export function RoleHome({ role, name, schoolName, context }: RoleHomeProps) {
  const plan = homePlan(role, context);
  const greeting = useGreeting();
  const firstName = name?.trim().split(/\s+/).find((p) => !/^(dr|mr|mrs|ms)\.?$/i.test(p));

  return (
    <div className="page-shell space-y-10">
      <header className="flex flex-col gap-5 border-b border-border pb-8 md:flex-row md:items-end md:justify-between">
        <div className="min-w-0">
          <h1 className="page-title">
            {greeting}
            {firstName ? `, ${firstName}` : ""}
          </h1>
          <p className="mt-2 text-[0.9375rem] text-muted-foreground">
            {plan.roleLabel}
            {schoolName ? ` at ${schoolName}` : ""}. {plan.intro}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {plan.actions.map((a) => (
            <Button key={a.href} asChild variant={a.primary ? "default" : "outline"}>
              <Link href={a.href}>
                {a.icon && <a.icon aria-hidden="true" />}
                {a.label}
              </Link>
            </Button>
          ))}
        </div>
      </header>

      {plan.notice && (
        <section className="flex flex-col gap-4 rounded-lg bg-info-soft p-5 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex gap-3">
            <Info className="mt-0.5 h-5 w-5 shrink-0 text-accent-foreground" aria-hidden="true" />
            <div>
              <h2 className="font-semibold text-foreground">{plan.notice.title}</h2>
              <p className="mt-1 max-w-[62ch] text-sm leading-relaxed text-muted-foreground">{plan.notice.body}</p>
            </div>
          </div>
          <Button asChild className="shrink-0">
            <Link href={plan.notice.action.href}>{plan.notice.action.label}</Link>
          </Button>
        </section>
      )}

      <div className="grid gap-8 lg:grid-cols-2">
        {plan.sections.map((section) => (
          <section key={section.title} aria-labelledby={`home-${section.title}`}>
            <h2 id={`home-${section.title}`} className="section-title mb-3">
              {section.title}
            </h2>
            <ul className="divide-y divide-border overflow-hidden rounded-lg border border-border bg-card">
              {section.links.map((link) => (
                <li key={link.href + link.title}>
                  <Link
                    href={link.href}
                    className="group flex items-center gap-4 px-4 py-3.5 transition-colors duration-150 hover:bg-muted/60 focus-visible:-outline-offset-2"
                  >
                    <link.icon className="h-5 w-5 shrink-0 text-muted-foreground" strokeWidth={1.75} aria-hidden="true" />
                    <span className="min-w-0 flex-1">
                      <span className="block text-[0.9375rem] font-semibold text-foreground">{link.title}</span>
                      <span className="block text-sm text-muted-foreground">{link.description}</span>
                    </span>
                    <ChevronRight
                      className="h-4 w-4 shrink-0 text-muted-foreground transition-transform duration-150 group-hover:translate-x-0.5"
                      aria-hidden="true"
                    />
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
    </div>
  );
}
