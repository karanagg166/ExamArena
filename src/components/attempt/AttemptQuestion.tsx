import React, { useEffect, useRef } from 'react';
import Image from 'next/image';
import { Flag } from 'lucide-react';
import { useAttemptEngine } from '@/hooks/useAttemptEngine';
import { useExamShortcuts, useShortcutPreference } from '@/hooks/useExamShortcuts';
import { Question } from '@/types/question';
import { Button } from '@/components/ui/button';
import { Checkbox } from '@/components/ui/checkbox';
import { controlClass } from '@/components/ui/input';
import { cn } from '@/lib/utils';

interface AttemptQuestionProps {
  question: Question;
  questionIndex?: number;
  totalQuestions?: number;
  /** Keyboard shortcuts are live (attempt running, no dialog on top). */
  shortcutsEnabled?: boolean;
  onNext?: () => void;
  onPrev?: () => void;
}

const answerHint: Record<string, string> = {
  MULTIPLE_CHOICE: 'Choose one answer',
  MULTIPLE_SELECT: 'Choose every answer that applies',
  TRUE_FALSE: 'True or false',
  SHORT_ANSWER: 'Write a short answer',
  ESSAY: 'Write your answer',
};

const countWords = (text: string) => (text.trim() ? text.trim().split(/\s+/).length : 0);

export const AttemptQuestion = ({
  question,
  questionIndex,
  totalQuestions,
  shortcutsEnabled = false,
  onNext,
  onPrev,
}: AttemptQuestionProps) => {
  const { answers, updateAnswer, markQuestionForReview, unmarkQuestionForReview } = useAttemptEngine();
  const headingRef = useRef<HTMLHeadingElement>(null);
  const firstRender = useRef(true);

  // Move focus to the new question so keyboard and screen reader users land
  // on it after using the palette or Previous/Next (not on first load).
  useEffect(() => {
    if (firstRender.current) {
      firstRender.current = false;
      return;
    }
    headingRef.current?.focus({ preventScroll: false });
  }, [question.id]);

  const answerState = answers[question.id];
  const isMarked = answerState?.status === 'MARKED_FOR_REVIEW';

  const handleOptionToggle = (optionId: string) => {
    let currentSelected = answerState?.selectedOptions?.map(o => o.optionId) || [];

    if (question.questionType === 'MULTIPLE_CHOICE' || question.questionType === 'TRUE_FALSE') {
      currentSelected = [optionId]; // Single selection
    } else if (question.questionType === 'MULTIPLE_SELECT') {
      if (currentSelected.includes(optionId)) {
        currentSelected = currentSelected.filter(id => id !== optionId);
      } else {
        currentSelected = [...currentSelected, optionId];
      }
    }

    updateAnswer(question.id, answerState?.textAnswer, currentSelected.map(id => ({ optionId: id })));
  };

  const handleTextChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    updateAnswer(question.id, e.target.value, answerState?.selectedOptions);
  };

  const clearResponse = () => {
    updateAnswer(question.id, "", []);
  };

  const toggleReviewMark = (checked: boolean | string) => {
    if (checked) {
      markQuestionForReview(question.id);
    } else {
      unmarkQuestionForReview(question.id);
    }
  };

  const selectedOptionsList = answerState?.selectedOptions?.map(o => o.optionId) || [];
  const options = question.options || [];
  const isChoice = ['MULTIPLE_CHOICE', 'MULTIPLE_SELECT', 'TRUE_FALSE'].includes(question.questionType);

  const [shortcutsOn, setShortcutsOn] = useShortcutPreference();
  useExamShortcuts(shortcutsEnabled && shortcutsOn, isChoice ? options.length : 0, {
    next: () => onNext?.(),
    prev: () => onPrev?.(),
    option: (index) => {
      const option = options[index];
      if (option) handleOptionToggle(option.id);
    },
    review: () => toggleReviewMark(!isMarked),
  });
  const displayNum = questionIndex !== undefined ? questionIndex + 1 : (question.questionNumber || 1);
  const words = countWords(answerState?.textAnswer || '');
  const overLimit = !!question.wordLimit && words > question.wordLimit;
  const hintId = `q-hint-${question.id}`;

  return (
    <article className="rounded-lg border border-border bg-card" aria-labelledby={`q-title-${question.id}`}>
      <header className="flex items-start justify-between gap-4 border-b border-border px-5 py-4 md:px-8">
        <div className="min-w-0">
          <h2
            id={`q-title-${question.id}`}
            ref={headingRef}
            tabIndex={-1}
            className="font-heading text-xl font-semibold text-foreground outline-none"
          >
            Question {displayNum}
            {totalQuestions ? <span className="sr-only"> of {totalQuestions}</span> : null}
          </h2>
          <p id={hintId} className="mt-0.5 text-sm text-muted-foreground">
            {answerHint[question.questionType] ?? question.questionType.replace(/_/g, ' ').toLowerCase()}
            {question.section ? ` · ${question.section}` : ''}
          </p>
        </div>
        <p className="shrink-0 pt-1 text-sm font-semibold tabular-nums text-foreground">
          {question.marks} mark{question.marks === 1 ? '' : 's'}
        </p>
      </header>

      <div className="space-y-6 px-5 py-6 md:px-8 md:py-8">
        <p className="max-w-[68ch] whitespace-pre-wrap text-[1.0625rem] leading-relaxed text-foreground md:text-lg">
          {question.text}
        </p>

        {question.imageUrl && (
          <Image
            src={question.imageUrl}
            alt={`Figure for question ${displayNum}`}
            width={768}
            height={432}
            unoptimized
            className="h-auto w-full max-w-md rounded-md border border-border"
          />
        )}

        {isChoice && (
          <fieldset aria-describedby={hintId}>
            <legend className="sr-only">Answer options for question {displayNum}</legend>
            <div className="space-y-2.5">
              {(question.options || []).map((option, idx) => {
                const selected = selectedOptionsList.includes(option.id);
                return (
                  <label
                    key={option.id}
                    className={cn(
                      'flex cursor-pointer items-start gap-3.5 rounded-md border px-4 py-3.5 transition-colors duration-150 has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-ring',
                      selected
                        ? 'border-primary bg-accent'
                        : 'border-border bg-card hover:border-input hover:bg-muted/50'
                    )}
                  >
                    <input
                      type={question.questionType === 'MULTIPLE_SELECT' ? 'checkbox' : 'radio'}
                      name={`question-${question.id}`}
                      value={option.id}
                      className="mt-0.5 h-[18px] w-[18px] shrink-0 cursor-pointer focus-visible:outline-none"
                      checked={selected}
                      onChange={() => handleOptionToggle(option.id)}
                    />
                    <span className="w-5 shrink-0 text-sm font-semibold text-muted-foreground" aria-hidden="true">
                      {String.fromCharCode(65 + idx)}
                    </span>
                    <span className="text-[0.9375rem] leading-relaxed text-foreground">{option.text}</span>
                  </label>
                );
              })}
            </div>
          </fieldset>
        )}

        {(question.questionType === 'SHORT_ANSWER' || question.questionType === 'ESSAY') && (
          <div className="space-y-1.5">
            <label htmlFor={`answer-${question.id}`} className="sr-only">
              Your answer to question {displayNum}
            </label>
            <textarea
              id={`answer-${question.id}`}
              aria-describedby={hintId}
              className={cn(controlClass, 'min-h-48 resize-y py-3 text-[0.9375rem] leading-relaxed', question.questionType === 'ESSAY' && 'min-h-72')}
              placeholder="Type your answer here..."
              value={answerState?.textAnswer || ''}
              onChange={handleTextChange}
            />
            <p className={cn('text-right text-xs tabular-nums', overLimit ? 'font-semibold text-warning' : 'text-muted-foreground')}>
              {words} {words === 1 ? 'word' : 'words'}
              {question.wordLimit ? ` of ${question.wordLimit}` : ''}
            </p>
          </div>
        )}
      </div>

      <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-border px-5 py-3 md:px-8">
        <label className="flex min-h-10 cursor-pointer items-center gap-2.5 text-sm">
          <Checkbox
            checked={isMarked}
            onCheckedChange={toggleReviewMark}
            className="data-[state=checked]:border-warning data-[state=checked]:bg-warning data-[state=checked]:text-card"
          />
          <Flag className={cn('h-4 w-4', isMarked ? 'text-warning' : 'text-muted-foreground')} aria-hidden="true" />
          <span className={cn(isMarked ? 'font-semibold text-foreground' : 'text-muted-foreground')}>
            {isMarked ? 'Flagged to review' : 'Mark for review'}
          </span>
        </label>

        <Button variant="ghost" size="sm" onClick={clearResponse} className="text-muted-foreground">
          Clear response
        </Button>
        {shortcutsEnabled && (
          <p className="w-full text-xs text-muted-foreground">
            {shortcutsOn ? (
              <span className="hidden md:inline">
                Keyboard: {isChoice && options.length > 0 && (
                  <>
                    <kbd className="font-mono">A</kbd>–<kbd className="font-mono">{String.fromCharCode(64 + Math.min(options.length, 26))}</kbd> choose ·{' '}
                  </>
                )}
                <kbd className="font-mono">←</kbd> <kbd className="font-mono">→</kbd> move · <kbd className="font-mono">R</kbd> mark for review ·{' '}
              </span>
            ) : (
              <span>Keyboard shortcuts are off. </span>
            )}
            <button
              type="button"
              onClick={() => setShortcutsOn(!shortcutsOn)}
              className="font-semibold text-primary underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
            >
              {shortcutsOn ? 'Turn off shortcuts' : 'Turn on shortcuts'}
            </button>
          </p>
        )}
      </footer>
    </article>
  );
};
