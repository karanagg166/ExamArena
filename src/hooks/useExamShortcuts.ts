import { useCallback, useEffect, useRef, useState } from "react";

export type ExamShortcut =
  | { type: "next" }
  | { type: "prev" }
  | { type: "option"; index: number }
  | { type: "review" };

interface KeyLike {
  key: string;
  ctrlKey?: boolean;
  metaKey?: boolean;
  altKey?: boolean;
  target?: EventTarget | null;
}

const TEXT_INPUT_TYPES = new Set(["text", "search", "email", "number", "tel", "url", "password"]);

function isTyping(target: EventTarget | null | undefined): boolean {
  if (!(target instanceof HTMLElement)) return false;
  if (target.isContentEditable || target instanceof HTMLTextAreaElement || target instanceof HTMLSelectElement) {
    return true;
  }
  return target instanceof HTMLInputElement && TEXT_INPUT_TYPES.has(target.type);
}

/**
 * Maps a key press on the exam screen to an action. Options use the letters
 * they are labelled with (A, B, C...), arrows move between questions and R
 * flags for review. Nothing fires while the student is typing an answer or
 * holding a modifier (browser shortcuts), and arrows are left alone on radio
 * buttons, where they already move the selection.
 */
export function resolveExamShortcut(event: KeyLike, optionCount: number): ExamShortcut | null {
  if (event.ctrlKey || event.metaKey || event.altKey || isTyping(event.target)) return null;
  const onRadio = event.target instanceof HTMLInputElement && event.target.type === "radio";
  if (event.key === "ArrowRight") return onRadio ? null : { type: "next" };
  if (event.key === "ArrowLeft") return onRadio ? null : { type: "prev" };
  if (event.key.length !== 1) return null;
  const letter = event.key.toUpperCase();
  const index = letter.charCodeAt(0) - 65;
  if (index >= 0 && index < Math.min(optionCount, 26)) return { type: "option", index };
  if (letter === "R") return { type: "review" };
  return null;
}

type ShortcutHandlers = {
  next: () => void;
  prev: () => void;
  option: (index: number) => void;
  review: () => void;
};

/** Listens for exam shortcuts while `enabled` (no dialog open, attempt live). */
export function useExamShortcuts(enabled: boolean, optionCount: number, handlers: ShortcutHandlers) {
  const handlersRef = useRef(handlers);
  useEffect(() => {
    handlersRef.current = handlers;
  });

  useEffect(() => {
    if (!enabled) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.defaultPrevented || event.repeat) return;
      const shortcut = resolveExamShortcut(event, optionCount);
      if (!shortcut) return;
      event.preventDefault();
      const h = handlersRef.current;
      if (shortcut.type === "option") h.option(shortcut.index);
      else h[shortcut.type]();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [enabled, optionCount]);
}

const SHORTCUTS_OFF_KEY = "examArena.examShortcutsOff";

/**
 * Whether the student wants the single-key shortcuts. WCAG 2.1.4 requires
 * letter shortcuts that act page-wide to be switchable off: speech-input
 * users dictate letters, and screen readers in forms mode pass them through.
 * The choice is remembered on this device.
 */
export function useShortcutPreference(): [boolean, (on: boolean) => void] {
  const [on, setOn] = useState(() => {
    try {
      return window.localStorage.getItem(SHORTCUTS_OFF_KEY) !== "1";
    } catch {
      return true;
    }
  });
  const update = useCallback((next: boolean) => {
    setOn(next);
    try {
      if (next) window.localStorage.removeItem(SHORTCUTS_OFF_KEY);
      else window.localStorage.setItem(SHORTCUTS_OFF_KEY, "1");
    } catch {
      // Private mode: the choice lasts for this page only.
    }
  }, []);
  return [on, update];
}
