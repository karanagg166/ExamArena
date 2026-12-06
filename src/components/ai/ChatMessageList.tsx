"use client";

import { AlertTriangle, Bot, ShieldAlert, User, Wrench } from "lucide-react";

import { cn } from "@/lib/utils";
import type { ChatResponse } from "@/types/ai";

export type ChatEntry =
  | { id: string; role: "user"; text: string }
  | { id: string; role: "assistant"; response: ChatResponse }
  | { id: string; role: "error"; text: string };

const REASON_LABELS: Record<string, string> = {
  PROMPT_INJECTION: "Blocked: instruction override attempt",
  ENCODED_INJECTION: "Blocked: encoded instructions",
  ACADEMIC_INTEGRITY: "Academic integrity",
  ACADEMIC_INTEGRITY_ACTIVE_EXAM: "Paused during your exam",
  EXAM_NOT_RELEASED: "Results not released",
  ANSWER_KEY_LEAK: "Answer key protected",
  AGENT_NOT_PERMITTED: "Not available for your role",
  PROVIDER_UNAVAILABLE: "AI temporarily unavailable",
};

function AssistantBubble({ response }: { response: ChatResponse }) {
  const flagged = response.status === "blocked" || response.status === "refused";
  return (
    <div
      className={cn(
        "rounded-xl border px-3 py-2 text-sm",
        flagged
          ? "border-warning/40 bg-warning/10 text-warning"
          : response.status === "error"
            ? "border-destructive/40 bg-destructive/10 text-destructive"
            : "border-border bg-muted text-foreground",
      )}
      data-status={response.status}
    >
      {flagged && response.reason && (
        <p className="mb-1 flex items-center gap-1 text-xs font-semibold">
          <ShieldAlert className="size-3.5" aria-hidden />
          {REASON_LABELS[response.reason] ?? response.reason}
        </p>
      )}
      <p className="whitespace-pre-wrap break-words">{response.answer}</p>
      {response.advisory && (
        <p className="mt-2 inline-flex items-center gap-1 rounded-sm bg-info-soft px-2 py-0.5 text-xs text-accent-foreground">
          <AlertTriangle className="size-3" aria-hidden />
          Advisory — a teacher makes the final decision
        </p>
      )}
      {response.toolCalls.length > 0 && (
        <ul className="mt-2 flex flex-wrap gap-1" aria-label="Data sources used">
          {response.toolCalls.map((call, index) => (
            <li
              key={`${call.name}-${index}`}
              className={cn(
                "inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-xs",
                call.status === "ok" ? "bg-success/15 text-success" : "bg-muted text-muted-foreground",
              )}
            >
              <Wrench className="size-3" aria-hidden />
              {call.name.replaceAll("_", " ")}
              {call.status !== "ok" && ` (${call.status})`}
            </li>
          ))}
        </ul>
      )}
      {response.drafts.length > 0 && (
        <div className="mt-2 space-y-1">
          <p className="text-xs text-[var(--text-dimmed)]">
            {response.drafts.length} draft question(s) — review and accept them in the exam editor.
          </p>
          <ol className="list-decimal space-y-1 pl-4 text-xs">
            {response.drafts.map((draft) => (
              <li key={draft.draftId}>{draft.text}</li>
            ))}
          </ol>
        </div>
      )}
    </div>
  );
}

export function ChatMessageList({ entries, pending }: { entries: ChatEntry[]; pending: boolean }) {
  return (
    <div className="flex flex-col gap-3" aria-live="polite" aria-busy={pending}>
      {entries.length === 0 && (
        <div className="space-y-2 text-sm text-muted-foreground">
          <p>Ask about results, weak topics, a class, or ideas for questions.</p>
          <p>It only reads data your account is allowed to see, and it won’t help during an exam.</p>
        </div>
      )}
      {entries.map((entry) => (
        <div key={entry.id} className={cn("flex gap-2", entry.role === "user" && "flex-row-reverse")}>
          <span className="mt-1 text-muted-foreground" aria-hidden>
            {entry.role === "user" ? <User className="size-4" /> : <Bot className="size-4" />}
          </span>
          <div className="max-w-[85%]">
            {entry.role === "user" && (
              <p className="rounded-lg bg-primary px-3 py-2 text-sm whitespace-pre-wrap text-primary-foreground">
                {entry.text}
              </p>
            )}
            {entry.role === "assistant" && <AssistantBubble response={entry.response} />}
            {entry.role === "error" && (
              <p role="alert" className="rounded-lg bg-danger-soft px-3 py-2 text-sm text-destructive">
                {entry.text}
              </p>
            )}
          </div>
        </div>
      ))}
      {pending && <p className="text-xs text-muted-foreground">Working on it…</p>}
    </div>
  );
}
