import React, { useMemo, useState, useEffect } from 'react';
import { useAttemptEngine } from '@/hooks/useAttemptEngine';
import { cn } from '@/lib/utils';
import type { Question } from '@/types';

type PaletteStatus = 'ANSWERED' | 'VISITED_NOT_ANSWERED' | 'MARKED_FOR_REVIEW' | 'NOT_VISITED';

/** One visual language for question state, shared by cells and legend. */
const cellStyle: Record<PaletteStatus, string> = {
  ANSWERED: 'border-primary bg-primary text-primary-foreground',
  MARKED_FOR_REVIEW: 'border-warning bg-warning-soft text-warning',
  VISITED_NOT_ANSWERED: 'border-dashed border-destructive/70 bg-card text-destructive',
  NOT_VISITED: 'border-border bg-card text-muted-foreground',
};

const statusLabel: Record<PaletteStatus, string> = {
  ANSWERED: 'Answered',
  VISITED_NOT_ANSWERED: 'Not Answered',
  MARKED_FOR_REVIEW: 'Marked Review',
  NOT_VISITED: 'Not Visited',
};

const spokenStatus: Record<PaletteStatus, string> = {
  ANSWERED: 'answered',
  VISITED_NOT_ANSWERED: 'seen, not answered',
  MARKED_FOR_REVIEW: 'flagged for review',
  NOT_VISITED: 'not opened yet',
};

export const AttemptSummary = ({ questions, onNavigate }: { questions: Question[]; onNavigate?: () => void }) => {
  const { answers, activeQuestionId, setActiveQuestion } = useAttemptEngine();

  const sections = useMemo(() => {
    const map = new Map<string, Question[]>();
    questions.forEach((q) => {
      const sec = q.section || "General";
      if (!map.has(sec)) map.set(sec, []);
      map.get(sec)!.push(q);
    });
    return Array.from(map.entries()).map(([name, qs]) => ({ name, questions: qs }));
  }, [questions]);

  const [activeTab, setActiveTab] = useState<string>(
    sections.length > 0 ? sections[0].name : "General"
  );

  // When the active question changes, show its section.
  useEffect(() => {
    if (activeQuestionId) {
      const activeQ = questions.find(q => q.id === activeQuestionId);
      if (activeQ) {
        // eslint-disable-next-line react-hooks/set-state-in-effect
        setActiveTab(activeQ.section || "General");
      }
    }
  }, [activeQuestionId, questions]);

  const statusOf = (qId: string) => (answers[qId]?.status || 'NOT_VISITED') as PaletteStatus;
  const count = (s: PaletteStatus) => questions.filter(q => statusOf(q.id) === s).length;
  const answered = count('ANSWERED');
  const marked = count('MARKED_FOR_REVIEW');
  const notAnswered = count('VISITED_NOT_ANSWERED');
  const notVisited = count('NOT_VISITED');
  const pct = questions.length ? Math.round((answered / questions.length) * 100) : 0;

  const currentSectionQuestions = sections.find(s => s.name === activeTab)?.questions || questions;

  return (
    <nav aria-label="Questions" className="flex h-full flex-col gap-4">
      <div>
        <div className="flex items-baseline justify-between">
          <h2 className="text-sm font-semibold text-foreground">Questions</h2>
          <p className="text-sm tabular-nums text-muted-foreground">
            <span className="font-semibold text-foreground">{answered}</span> of {questions.length} answered
          </p>
        </div>
        <div
          className="mt-2 h-1.5 overflow-hidden rounded-full bg-[var(--surface-3)]"
          role="progressbar"
          aria-label="Questions answered"
          aria-valuemin={0}
          aria-valuemax={questions.length}
          aria-valuenow={answered}
        >
          <div className="h-full rounded-full bg-primary transition-[width] duration-300" style={{ width: `${pct}%` }} />
        </div>
      </div>

      {sections.length > 1 && (
        <div className="flex gap-1 overflow-x-auto rounded-md bg-[var(--surface-3)] p-1" style={{ scrollbarWidth: 'none' }}>
          {sections.map(section => (
            <button
              key={section.name}
              type="button"
              onClick={() => setActiveTab(section.name)}
              aria-pressed={activeTab === section.name}
              className={cn(
                "flex-1 whitespace-nowrap rounded-sm px-3 py-1.5 text-xs font-semibold transition-colors",
                activeTab === section.name
                  ? "bg-card text-foreground shadow-sm"
                  : "text-muted-foreground hover:text-foreground"
              )}
            >
              {section.name}
            </button>
          ))}
        </div>
      )}

      <ol className="grid grid-cols-5 content-start gap-2">
        {currentSectionQuestions.map((q) => {
          const absoluteIdx = questions.findIndex(globalQ => globalQ.id === q.id);
          const isActive = activeQuestionId === q.id;
          const status = statusOf(q.id);

          return (
            <li key={q.id}>
              <button
                type="button"
                onClick={() => { setActiveQuestion(q.id); onNavigate?.(); }}
                aria-current={isActive ? 'step' : undefined}
                aria-label={`Question ${absoluteIdx + 1}, ${spokenStatus[status]}`}
                className={cn(
                  "flex aspect-square w-full items-center justify-center rounded-sm border text-sm font-semibold tabular-nums transition-[background-color,border-color,box-shadow] duration-150 active:scale-95",
                  cellStyle[status],
                  isActive && "ring-2 ring-foreground ring-offset-2 ring-offset-[var(--background)]"
                )}
              >
                {absoluteIdx + 1}
              </button>
            </li>
          );
        })}
      </ol>

      <dl className="mt-auto grid grid-cols-2 gap-x-3 gap-y-2 border-t border-border pt-4 text-xs text-muted-foreground">
        {([
          ['ANSWERED', answered],
          ['MARKED_FOR_REVIEW', marked],
          ['VISITED_NOT_ANSWERED', notAnswered],
          ['NOT_VISITED', notVisited],
        ] as [PaletteStatus, number][]).map(([s, n]) => (
          <div key={s} className="flex items-center gap-2">
            <span className={cn("h-3.5 w-3.5 shrink-0 rounded-[3px] border", cellStyle[s])} aria-hidden="true" />
            <dt>{statusLabel[s]}</dt>
            <dd className="ml-auto font-semibold tabular-nums text-foreground">{n}</dd>
          </div>
        ))}
      </dl>
    </nav>
  );
};
