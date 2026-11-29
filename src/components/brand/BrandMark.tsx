import Link from "next/link";
import { cn } from "@/lib/utils";

/**
 * The ExamArena mark: a filled answer bubble beside the ruled lines of an
 * answer row. Drawn in currentColor-free SVG so it reads in both themes.
 */
export function BrandGlyph({ className }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 64 64"
      aria-hidden="true"
      className={cn("h-8 w-8 shrink-0", className)}
    >
      <rect width="64" height="64" rx="14" className="fill-primary" />
      <circle cx="22" cy="32" r="9" className="fill-primary-foreground" />
      <rect x="36" y="23" width="18" height="4" rx="2" className="fill-primary-foreground" opacity="0.9" />
      <rect x="36" y="30" width="14" height="4" rx="2" className="fill-primary-foreground" opacity="0.6" />
      <rect x="36" y="37" width="16" height="4" rx="2" className="fill-primary-foreground" opacity="0.6" />
    </svg>
  );
}

interface BrandMarkProps {
  href?: string;
  /** Hide the word mark (collapsed sidebar). */
  compact?: boolean;
  className?: string;
}

export function BrandMark({ href = "/", compact = false, className }: BrandMarkProps) {
  return (
    <Link
      href={href}
      aria-label="ExamArena home"
      className={cn("inline-flex items-center gap-2.5 rounded-md", className)}
    >
      <BrandGlyph />
      {!compact && (
        <span className="font-heading text-[1.0625rem] font-semibold tracking-[-0.01em] text-foreground">
          ExamArena
        </span>
      )}
    </Link>
  );
}
