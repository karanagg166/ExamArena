/* eslint-disable react-hooks/exhaustive-deps */
// src/hooks/useProctoring.ts
import { useEffect, useRef, useCallback, useState } from "react"
import { api } from "@/lib/axios"

interface ProctoringConfig {
    maxWarnings?: number          // auto-submit after X violations (default 3)
    initialWarningCount?: number  // restore warning count on resume/refresh
    attemptId?: string | null     // persistent audit logging
    onWarning: (count: number, reason: string) => void
    onAutoSubmit: () => void     // called when max warnings reached
    onFullscreenExit?: () => void
    enabled: boolean             // false when exam submitted
}

export const useProctoring = ({
    maxWarnings = 3,
    initialWarningCount = 0,
    attemptId = null,
    onWarning,
    onAutoSubmit,
    onFullscreenExit,
    enabled,
}: ProctoringConfig) => {
    const [warningCount, setWarningCount] = useState(initialWarningCount)
    const [isFullscreen, setIsFullscreen] = useState(false)
    const warningRef = useRef(initialWarningCount)
    const enabledRef = useRef(enabled)

    // Store callbacks and configs in refs to guarantee event listeners always invoke the freshest callbacks
    const onAutoSubmitRef = useRef(onAutoSubmit)
    onAutoSubmitRef.current = onAutoSubmit

    const onWarningRef = useRef(onWarning)
    onWarningRef.current = onWarning

    const onFullscreenExitRef = useRef(onFullscreenExit)
    onFullscreenExitRef.current = onFullscreenExit

    const maxWarningsRef = useRef(maxWarnings)
    maxWarningsRef.current = maxWarnings

    const attemptIdRef = useRef(attemptId)
    attemptIdRef.current = attemptId

    // Keep enabled ref in sync
    useEffect(() => {
        enabledRef.current = enabled
    }, [enabled])

    // Update warning count if initialWarningCount changes (e.g. hydrated from server)
    useEffect(() => {
        if (initialWarningCount > warningRef.current) {
            warningRef.current = initialWarningCount
            setWarningCount(initialWarningCount)
        }
    }, [initialWarningCount])

    // A resumed attempt that already reached the limit (e.g. the page was
    // reloaded right after the last violation) must still be auto-submitted.
    const resumeSubmittedRef = useRef(false)
    useEffect(() => {
        if (!enabled || resumeSubmittedRef.current) return
        if (warningRef.current >= maxWarningsRef.current) {
            resumeSubmittedRef.current = true
            enabledRef.current = false
            onAutoSubmitRef.current?.()
        }
    }, [enabled, initialWarningCount])

    // ── Enter Fullscreen ───────────────────────────────────────────
    const enterFullscreen = useCallback(async () => {
        try {
            if (!document.fullscreenElement) {
                await document.documentElement.requestFullscreen()
            }
            setIsFullscreen(true)
        } catch {
            console.warn("Fullscreen request denied or failed")
        }
    }, [])

    const lastWarningTimeRef = useRef(0)

    // ── Trigger Warning ───────────────────────────────────────────
    const triggerWarning = useCallback((reason: string) => {
        if (!enabledRef.current) return
        
        // Cooldown of 500ms to avoid double counting triggered by simultaneous events (e.g. blur + fullscreenexit)
        const now = Date.now()
        if (now - lastWarningTimeRef.current < 500) {
            return
        }
        lastWarningTimeRef.current = now

        warningRef.current += 1
        const newCount = warningRef.current
        setWarningCount(newCount)
        onWarningRef.current?.(newCount, reason)

        const currentAttemptId = attemptIdRef.current
        const report = currentAttemptId ? api.post<{ warningCount: number }>(
            `/api/v1/attempts/${currentAttemptId}/proctoring-violation`,
            { violationType: reason, eventId: globalThis.crypto?.randomUUID?.() },
            { timeout: 5000 },
        ).catch(() => {
            console.warn("Failed to record proctoring signal")
        }) : undefined

        const submit = () => {
            enabledRef.current = false
            onAutoSubmitRef.current?.()
        }
        if (newCount >= maxWarningsRef.current) {
            enabledRef.current = false
            if (report) void report.then(submit)
            else submit()
        } else if (report) {
            void report.then((response) => {
                if (!response || !enabledRef.current || attemptIdRef.current !== currentAttemptId) return
                const confirmedCount = response.data?.warningCount
                if (typeof confirmedCount !== "number" || confirmedCount <= warningRef.current) return
                warningRef.current = confirmedCount
                setWarningCount(confirmedCount)
                onWarningRef.current?.(confirmedCount, reason)
                if (confirmedCount >= maxWarningsRef.current) submit()
            })
        }
    }, [])

    useEffect(() => {
        if (!enabled) return

        // ── 1. Fullscreen Change ─────────────────────────────────────
        const handleFullscreenChange = () => {
            if (!document.fullscreenElement) {
                setIsFullscreen(false)
                onFullscreenExitRef.current?.()
                triggerWarning("Exited fullscreen")
            } else {
                setIsFullscreen(true)
            }
        }

        // ── 2. Tab Visibility ────────────────────────────────────────
        const handleVisibilityChange = () => {
            if (document.hidden) {
                triggerWarning("Switched tab or minimized window")
            }
        }

        // ── 3. Window Blur (Alt+Tab, clicked outside) ────────────────
        const handleWindowBlur = () => {
            triggerWarning("Window lost focus")
        }

        // ── 4. Right Click Disabled ──────────────────────────────────
        const handleContextMenu = (e: MouseEvent) => {
            e.preventDefault()
        }

        // ── 5. Keyboard Shortcuts Blocked ───────────────────────────
        const handleKeyDown = (e: KeyboardEvent) => {
            // NOTE: Escape key exits fullscreen at the browser level BEFORE JS can intercept it.
            // We handle that via fullscreenchange event, NOT by blocking Escape.
            const isCmdOrCtrl = e.ctrlKey || e.metaKey
            const keyLower = e.key.toLowerCase()

            const blocked = [
                // Tab switching
                isCmdOrCtrl && keyLower === "tab",
                e.altKey && keyLower === "tab",
                isCmdOrCtrl && e.altKey && (keyLower === "i" || keyLower === "j" || keyLower === "c"),
                // New tab/window
                isCmdOrCtrl && keyLower === "t",
                isCmdOrCtrl && keyLower === "n",
                isCmdOrCtrl && keyLower === "w",
                // DevTools
                e.key === "F12",
                isCmdOrCtrl && e.shiftKey && keyLower === "i",
                isCmdOrCtrl && e.shiftKey && keyLower === "j",
                isCmdOrCtrl && e.shiftKey && keyLower === "c",
                // Print screen
                e.key === "PrintScreen",
                // Reload
                e.key === "F5",
                isCmdOrCtrl && keyLower === "r",
                // Copy/paste
                isCmdOrCtrl && keyLower === "c",
                isCmdOrCtrl && keyLower === "v",
                isCmdOrCtrl && keyLower === "a",
                isCmdOrCtrl && keyLower === "x",
                isCmdOrCtrl && keyLower === "s",
                isCmdOrCtrl && keyLower === "p",
            ]

            if (blocked.some(Boolean)) {
                e.preventDefault()
                e.stopPropagation()

                if (e.key === "F12" || (isCmdOrCtrl && e.shiftKey)) {
                    triggerWarning("Attempted to open DevTools")
                }
            }
        }

        // ── 6. Text Selection Disabled ───────────────────────────────
        const handleSelectStart = (e: Event) => {
            // Allow selection inside textarea elements (for typing answers)
            if ((e.target as HTMLElement)?.tagName === "TEXTAREA") return
            e.preventDefault()
        }

        // ── 7. Clipboard Disabled (copy, cut and paste, incl. menu/drag paths) ──
        const handleClipboard = (e: ClipboardEvent) => {
            e.preventDefault()
        }
        const handleDrop = (e: DragEvent) => {
            e.preventDefault()
        }

        // ── Register All Listeners ───────────────────────────────────
        document.addEventListener("fullscreenchange", handleFullscreenChange)
        document.addEventListener("visibilitychange", handleVisibilityChange)
        document.addEventListener("contextmenu", handleContextMenu)
        document.addEventListener("keydown", handleKeyDown)
        document.addEventListener("selectstart", handleSelectStart)
        document.addEventListener("copy", handleClipboard)
        document.addEventListener("cut", handleClipboard)
        document.addEventListener("paste", handleClipboard)
        document.addEventListener("drop", handleDrop)
        window.addEventListener("blur", handleWindowBlur)

        // ── Check current fullscreen state on mount ──────────────────
        setIsFullscreen(!!document.fullscreenElement)

        // ── Cleanup ──────────────────────────────────────────────────
        return () => {
            document.removeEventListener("fullscreenchange", handleFullscreenChange)
            document.removeEventListener("visibilitychange", handleVisibilityChange)
            document.removeEventListener("contextmenu", handleContextMenu)
            document.removeEventListener("keydown", handleKeyDown)
            document.removeEventListener("selectstart", handleSelectStart)
            document.removeEventListener("copy", handleClipboard)
            document.removeEventListener("cut", handleClipboard)
            document.removeEventListener("paste", handleClipboard)
            document.removeEventListener("drop", handleDrop)
            window.removeEventListener("blur", handleWindowBlur)
            // Fullscreen is NOT left here: this cleanup also runs when the
            // page pauses proctoring for a submit that may still fail.
        }
    }, [enabled])

    // Leave fullscreen only when the exam screen goes away.
    useEffect(() => () => {
        if (typeof document !== "undefined" && document.fullscreenElement) {
            document.exitFullscreen().catch(() => {})
        }
    }, [])

    return {
        isFullscreen,
        warningCount,
        enterFullscreen,
    }
}