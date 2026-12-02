import { useCallback, useEffect, useRef, useState } from "react";
import { apiRequest } from "../services/api";

interface BrowserProctorOptions {
  examSessionId: string;
  enabled: boolean;
  fullscreenRequired: boolean;
  onViolationAlert?: (message: string, action?: string, riskScore?: number) => void;
  onAutoSubmit?: (reason: string) => void;
  onCameraWarning?: (count: number, max: number, message: string) => void;
}

export function useBrowserProctor({
  examSessionId,
  enabled,
  fullscreenRequired,
  onViolationAlert,
  onAutoSubmit,
  onCameraWarning,
}: BrowserProctorOptions) {
  const [violationCount, setViolationCount] = useState(0);
  const [isFullscreen, setIsFullscreen] = useState(Boolean(document.fullscreenElement));
  const [riskScore, setRiskScore] = useState(0);
  const [riskLevel, setRiskLevel] = useState("normal");
  const lastReportRef = useRef<Record<string, number>>({});

  // Stabilize callback references so parent timer re-renders never tear down DOM listeners
  const onViolationAlertRef = useRef(onViolationAlert);
  const onAutoSubmitRef = useRef(onAutoSubmit);
  const onCameraWarningRef = useRef(onCameraWarning);
  useEffect(() => {
    onViolationAlertRef.current = onViolationAlert;
    onAutoSubmitRef.current = onAutoSubmit;
    onCameraWarningRef.current = onCameraWarning;
  }, [onViolationAlert, onAutoSubmit, onCameraWarning]);

  const emitEvent = useCallback(
    async (eventType: string, details: Record<string, unknown> = {}) => {
      if (!enabled || !examSessionId) return;
      const now = Date.now();
      const isImmediateTerminationEvent = eventType === "tab_switch" || eventType === "browser_minimized";
      if (!isImmediateTerminationEvent && now - (lastReportRef.current[eventType] || 0) < 3000) return;
      lastReportRef.current[eventType] = now;

      try {
        const res = await apiRequest<{
          logged: boolean;
          risk_score?: number;
          risk_level?: string;
          recommended_action?: string;
          auto_submitted?: boolean;
          camera_warning_count?: number;
          max_camera_warnings?: number;
          warning_message?: string | null;
        }>("/proctoring/browser-event", {
          method: "POST",
          body: JSON.stringify({ exam_session_id: examSessionId, event_type: eventType, details }),
        });

        if (typeof res.risk_score === "number") setRiskScore(res.risk_score);
        if (res.risk_level) setRiskLevel(res.risk_level);

        if (res.auto_submitted || res.recommended_action === "auto_submit") {
          onAutoSubmitRef.current?.(res.warning_message || "Examination ended and auto-submitted due to proctoring policy.");
          return;
        }

        if (res.warning_message && typeof res.camera_warning_count === "number") {
          onCameraWarningRef.current?.(
            res.camera_warning_count,
            res.max_camera_warnings ?? 3,
            res.warning_message
          );
        }

        if (res.logged) {
          setViolationCount((c) => c + 1);
          onViolationAlertRef.current?.(
            `Proctoring notice: ${eventType.replace(/_/g, " ")} recorded.`,
            res.recommended_action,
            res.risk_score
          );
        }
      } catch {
        // Non-blocking telemetry
      }
    },
    [enabled, examSessionId]
  );

  const requestFullscreen = useCallback(async () => {
    try {
      if (!document.fullscreenElement && document.documentElement.requestFullscreen) {
        await document.documentElement.requestFullscreen();
      }
    } catch {
      // Browser may block programmatic fullscreen without gesture
    }
  }, []);

  useEffect(() => {
    if (!enabled) return;

    const handleVisibility = () => {
      if (document.hidden) {
        void emitEvent("tab_switch", { visibilityState: document.visibilityState });
      }
    };
    const handleBlur = () => {
      void emitEvent("window_blur", {});
    };
    const handleFullscreen = () => {
      const fs = Boolean(document.fullscreenElement);
      setIsFullscreen(fs);
      if (!fs && fullscreenRequired) {
        void emitEvent("fullscreen_exit", {});
      }
    };
    const handleCopy = (e: ClipboardEvent) => {
      e.preventDefault();
      void emitEvent("copy_attempt", {});
    };
    const handlePaste = (e: ClipboardEvent) => {
      e.preventDefault();
      void emitEvent("paste_attempt", {});
    };
    const handleContextMenu = (e: MouseEvent) => {
      e.preventDefault();
      void emitEvent("right_click", {});
    };
    const handleBeforePrint = () => {
      void emitEvent("print_attempt", {});
    };
    const handleKeyDown = (e: KeyboardEvent) => {
      const ctrl = e.ctrlKey || e.metaKey;
      const key = e.key.toLowerCase();
      if (
        e.key === "F12" ||
        (ctrl && e.shiftKey && ["i", "j", "c"].includes(key)) ||
        (ctrl && ["p", "u"].includes(key))
      ) {
        e.preventDefault();
        void emitEvent(key === "p" ? "print_attempt" : "restricted_shortcut", { key: e.key });
      }
    };

    document.addEventListener("visibilitychange", handleVisibility);
    window.addEventListener("blur", handleBlur);
    document.addEventListener("fullscreenchange", handleFullscreen);
    document.addEventListener("copy", handleCopy);
    document.addEventListener("paste", handlePaste);
    document.addEventListener("contextmenu", handleContextMenu);
    window.addEventListener("beforeprint", handleBeforePrint);
    window.addEventListener("keydown", handleKeyDown);

    return () => {
      document.removeEventListener("visibilitychange", handleVisibility);
      window.removeEventListener("blur", handleBlur);
      document.removeEventListener("fullscreenchange", handleFullscreen);
      document.removeEventListener("copy", handleCopy);
      document.removeEventListener("paste", handlePaste);
      document.removeEventListener("contextmenu", handleContextMenu);
      window.removeEventListener("beforeprint", handleBeforePrint);
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [enabled, fullscreenRequired, emitEvent]);

  return { violationCount, isFullscreen, riskScore, riskLevel, requestFullscreen, emitEvent };
}
