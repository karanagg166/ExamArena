"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { usePathname } from "next/navigation";
import { MessageCircleQuestion, Send, X } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { aiApi, aiErrorMessage } from "@/lib/api/ai";
import { useAuthStore } from "@/stores";
import { AI_MESSAGE_LIMIT, type AgentInfo, type AgentName, type ChatScope } from "@/types/ai";
import { ChatMessageList, type ChatEntry } from "./ChatMessageList";

const AI_ROLES = new Set(["TEACHER", "PRINCIPAL", "STUDENT", "ADMIN"]);

/** Derive the trusted-by-backend-anyway scope ids from the current route. */
export function scopeFromPath(pathname: string): ChatScope {
  const scope: ChatScope = {};
  const exam = pathname.match(/\/exams\/([A-Za-z0-9_-]+)/);
  if (exam && exam[1] !== "create") scope.examId = exam[1];
  const attempt = pathname.match(/\/results\/([A-Za-z0-9_-]+)/);
  if (attempt) scope.attemptId = attempt[1];
  const klass = pathname.match(/\/classes\/([A-Za-z0-9_-]+)/);
  if (klass && klass[1] !== "new") scope.classId = klass[1];
  return scope;
}

let nextId = 0;
const newId = () => `m${++nextId}`;

export function AssistantPanel({ context }: { context?: ChatScope }) {
  const pathname = usePathname() ?? "";
  const role = useAuthStore((s) => s.user?.role)?.toUpperCase();
  const [open, setOpen] = useState(false);
  const [agents, setAgents] = useState<AgentInfo[]>([]);
  const [agent, setAgent] = useState<AgentName | "">("");
  const [message, setMessage] = useState("");
  const [entries, setEntries] = useState<ChatEntry[]>([]);
  const [pending, setPending] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);

  const hidden = !role || !AI_ROLES.has(role) || pathname.includes("/attempt");

  useEffect(() => {
    if (!open || hidden || agents.length) return;
    aiApi.listAgents().then(setAgents).catch(() => setAgents([]));
  }, [open, hidden, agents.length]);

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: "end" });
  }, [entries, pending]);

  if (hidden) return null;

  const send = async (event: FormEvent) => {
    event.preventDefault();
    const text = message.trim();
    if (!text || pending || text.length > AI_MESSAGE_LIMIT) return;
    setEntries((list) => [...list, { id: newId(), role: "user", text }]);
    setMessage("");
    setPending(true);
    try {
      const response = await aiApi.chat({
        message: text,
        agent: agent || null,
        context: { ...scopeFromPath(pathname), ...context },
      });
      setEntries((list) => [...list, { id: newId(), role: "assistant", response }]);
    } catch (error) {
      setEntries((list) => [...list, { id: newId(), role: "error", text: aiErrorMessage(error) }]);
    } finally {
      setPending(false);
    }
  };

  if (!open) {
    return (
      <Button
        variant="outline"
        className="fixed right-4 bottom-20 z-40 h-11 w-11 bg-popover px-0 shadow-md md:bottom-6 md:w-auto md:px-4"
        onClick={() => setOpen(true)}
        aria-label="Open AI assistant"
      >
        <MessageCircleQuestion aria-hidden="true" /> <span className="hidden md:inline">Assistant</span>
      </Button>
    );
  }

  return (
    <section
      role="dialog"
      aria-label="AI assistant"
      className="fixed right-2 bottom-20 z-50 flex max-h-[75vh] w-[calc(100vw-1rem)] max-w-md flex-col rounded-lg border border-border bg-popover shadow-lg animate-scale-in md:right-6 md:bottom-6"
    >
      <header className="flex items-center gap-2 border-b border-border px-4 py-3">
        <MessageCircleQuestion className="size-4 text-muted-foreground" aria-hidden />
        <h2 className="flex-1 text-sm font-semibold text-foreground">Assistant</h2>
        <label className="sr-only" htmlFor="ai-agent-select">Assistant</label>
        <select
          id="ai-agent-select"
          value={agent}
          onChange={(e) => setAgent(e.target.value as AgentName | "")}
          className="h-8 rounded-md border border-input bg-card px-2 text-xs text-foreground"
        >
          <option value="">Choose for me</option>
          {agents.map((a) => (
            <option key={a.name} value={a.name} title={a.description}>{a.title}</option>
          ))}
        </select>
        <Button variant="ghost" size="icon-sm" onClick={() => setOpen(false)} aria-label="Close AI assistant">
          <X />
        </Button>
      </header>
      <div className="flex-1 overflow-y-auto px-4 py-3">
        <ChatMessageList entries={entries} pending={pending} />
        <div ref={endRef} />
      </div>
      <form onSubmit={send} className="border-t border-border p-3">
        <label htmlFor="ai-message" className="sr-only">Message</label>
        <Textarea
          id="ai-message"
          value={message}
          maxLength={AI_MESSAGE_LIMIT}
          onChange={(e) => setMessage(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              void send(e as unknown as FormEvent);
            }
          }}
          placeholder="Ask about an exam, a class or a topic…"
          className="min-h-16 resize-none"
        />
        <div className="mt-2 flex items-center justify-between">
          <span className="text-xs text-muted-foreground">
            {message.length}/{AI_MESSAGE_LIMIT} · Answers can be wrong; check before you act
          </span>
          <Button type="submit" variant="primary" size="sm" disabled={pending || !message.trim()}>
            <Send /> Send
          </Button>
        </div>
      </form>
    </section>
  );
}
