"use client";

import { useEffect, useRef, type ReactNode } from "react";

type ImportDialogProps = {
  label: string;
  busy: boolean;
  onClose: () => void;
  children: ReactNode;
};

export default function ImportDialog({ label, busy, onClose, children }: ImportDialogProps) {
  const ref = useRef<HTMLDialogElement>(null);

  // Keep the review above the dashboard sidebar and floating controls.
  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    dialog.showModal();
    return () => dialog.close();
  }, []);

  return (
    <dialog
      ref={ref}
      aria-label={label}
      onCancel={(event) => {
        event.preventDefault();
        if (!busy) onClose();
      }}
      className="fixed inset-0 m-auto w-full max-w-none max-h-none border-0 bg-transparent p-0 text-foreground backdrop:bg-black/65"
    >
      <div className="flex items-center justify-center p-4">{children}</div>
    </dialog>
  );
}
