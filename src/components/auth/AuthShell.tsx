import * as React from "react";
import { BrandMark } from "@/components/brand/BrandMark";
import { cn } from "@/lib/utils";

interface AuthShellProps {
  title: string;
  description?: React.ReactNode;
  children: React.ReactNode;
  /** Helpful context shown beside the form on wide screens. */
  aside?: React.ReactNode;
  /** Wider form column for multi-field signup forms. */
  wide?: boolean;
  footer?: React.ReactNode;
}

/**
 * Layout for sign-in and sign-up: the form sits on the left like the answer
 * column of a paper, with plain guidance on the right on wide screens.
 */
export function AuthShell({ title, description, children, aside, wide = false, footer }: AuthShellProps) {
  return (
    <div className="flex min-h-screen flex-col bg-background">
      <header className="mx-auto flex w-full max-w-6xl items-center justify-between px-4 py-5 md:px-8">
        <BrandMark />
      </header>

      <main
        className={cn(
          "mx-auto grid w-full max-w-6xl flex-1 gap-10 px-4 pb-16 pt-4 md:px-8 lg:pt-12",
          aside && "lg:grid-cols-[minmax(0,1fr)_minmax(0,22rem)] lg:gap-20",
        )}
      >
        <section className={cn("w-full", wide ? "max-w-2xl" : "max-w-md")} aria-labelledby="auth-title">
          <h1 id="auth-title" className="page-title">
            {title}
          </h1>
          {description && <p className="mt-2 text-[0.9375rem] text-muted-foreground">{description}</p>}
          <div className="mt-8">{children}</div>
          {footer && <div className="mt-8 border-t border-border pt-6 text-sm text-muted-foreground">{footer}</div>}
        </section>

        {aside && (
          <aside className="hidden self-start rounded-lg border border-border bg-card p-6 lg:block">{aside}</aside>
        )}
      </main>
    </div>
  );
}

/** A ruled list of "who / what" rows used in the auth aside. */
export function GuideList({ items }: { items: { term: string; detail: string }[] }) {
  return (
    <dl className="divide-y divide-border">
      {items.map((item) => (
        <div key={item.term} className="py-3 first:pt-0 last:pb-0">
          <dt className="text-sm font-semibold text-foreground">{item.term}</dt>
          <dd className="mt-0.5 text-sm leading-relaxed text-muted-foreground">{item.detail}</dd>
        </div>
      ))}
    </dl>
  );
}
