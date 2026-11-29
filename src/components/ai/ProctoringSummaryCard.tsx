"use client";

import { useState } from "react";
import { Loader2, ShieldCheck } from "lucide-react";

import { Button } from "@/components/ui/button";
import { aiApi, aiErrorMessage } from "@/lib/api/ai";
import { cn } from "@/lib/utils";
import type { ProctoringSummary } from "@/types/ai";

const RISK_STYLES: Record<ProctoringSummary["riskLevel"], string> = {
  LOW: "bg-emerald-500/15 text-emerald-200",
  MEDIUM: "bg-amber-500/15 text-amber-200",
  HIGH: "bg-red-500/15 text-red-200",
};

export function ProctoringSummaryCard({ attemptId }: { attemptId: string }) {
  const [summary, setSummary] = useState<ProctoringSummary | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      setSummary(await aiApi.proctoringSummary(attemptId));
    } catch (err) {
      setError(aiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <section
      aria-label="AI proctoring summary"
      className="mx-auto my-6 max-w-5xl space-y-3 rounded-xl border border-[var(--border-subtle)] p-4"
    >
      <div className="flex items-center justify-between gap-2">
        <h2 className="flex items-center gap-2 text-sm font-semibold text-[var(--text-primary)]">
          <ShieldCheck className="size-4 text-indigo-400" aria-hidden /> Proctoring review
        </h2>
        <Button variant="outline" size="sm" onClick={load} disabled={loading}>
          {loading && <Loader2 className="animate-spin" />}
          {summary ? "Refresh summary" : "Summarise signals with AI"}
        </Button>
      </div>
      {error && <p role="alert" className="text-sm text-red-400">{error}</p>}
      {summary && (
        <div className="space-y-2 text-sm">
          <p className="flex items-center gap-2">
            <span className="text-[var(--text-dimmed)]">Review priority:</span>
            <span className={cn("rounded-md px-2 py-0.5 text-xs font-semibold", RISK_STYLES[summary.riskLevel])}>
              {summary.riskLevel}
            </span>
          </p>
          <p className="whitespace-pre-wrap text-[var(--text-secondary)]">{summary.summary}</p>
          {summary.signals.length > 0 && (
            <ul className="flex flex-wrap gap-2 text-xs">
              {summary.signals.map((s) => (
                <li key={s.type} className="rounded-md bg-zinc-500/20 px-2 py-0.5">{s.type}: {s.count}</li>
              ))}
            </ul>
          )}
          <p className="text-xs text-[var(--text-dimmed)]">
            Advisory only — browser signals can be wrong. A teacher reviews and decides; nothing is penalised automatically.
          </p>
        </div>
      )}
    </section>
  );
}
