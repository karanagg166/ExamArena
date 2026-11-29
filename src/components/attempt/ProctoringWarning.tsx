"use client"
import { ShieldAlert } from "lucide-react"
import { Button } from "@/components/ui/button"

interface Props {
    count: number
    max: number
    reason: string
    onDismiss: () => void
}

// The reason strings are also sent to the server, so they stay as they are;
// this only changes how they read to the student.
const humaneReason: Record<string, string> = {
    "Exited fullscreen": "the exam left full screen",
    "Switched tab or minimized window": "you switched tabs or minimised the window",
    "Window lost focus": "another window came to the front",
    "Attempted to open DevTools": "developer tools were opened",
}

/**
 * Shown when the exam window loses focus or full screen. Firm about the rule,
 * plain about the consequence, and never accusatory: people switch tabs by
 * accident.
 */
export const ProctoringWarning = ({ count, max, reason, onDismiss }: Props) => {
    const what = humaneReason[reason] ?? reason.toLowerCase()
    const remaining = Math.max(0, max - count)
    const final = count >= max

    return (
        <div className="fixed inset-0 z-[9999] flex items-center justify-center bg-black/60 p-4">
            <div
                role="alertdialog"
                aria-modal="true"
                aria-labelledby="proctoring-title"
                aria-describedby="proctoring-body"
                className="w-full max-w-md rounded-lg border border-border bg-popover p-6 shadow-lg"
            >
                <div className="flex items-center gap-2 text-sm font-semibold text-warning">
                    <ShieldAlert className="h-5 w-5" aria-hidden="true" />
                    Warning {count}/{max}
                </div>

                <h2 id="proctoring-title" className="mt-3 font-heading text-xl font-semibold text-foreground">
                    {final ? "Your exam is being submitted" : "Please stay on the exam screen"}
                </h2>

                <div id="proctoring-body" className="mt-3 space-y-2 text-[0.9375rem] leading-relaxed text-muted-foreground">
                    <p>
                        It looks like <span className="font-semibold text-foreground">{what}</span>. This has been
                        recorded for your teacher.
                    </p>
                    <p>
                        {final
                            ? "That was the last warning allowed, so the exam is being submitted now with the answers you have saved."
                            : remaining === 1
                                ? "One more and your exam will be submitted automatically."
                                : `${remaining} more and your exam will be submitted automatically.`}
                    </p>
                </div>

                {!final && (
                    <Button onClick={onDismiss} size="lg" className="mt-6 w-full" autoFocus>
                        I Understand, return to the exam
                    </Button>
                )}
            </div>
        </div>
    )
}
