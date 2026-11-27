import { useCallback, useEffect, useRef, useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";
import { AlertTriangle, Bookmark, Camera, Check, Clock, Maximize2, Send } from "lucide-react";
import { QuestionRenderer } from "../components/QuestionRenderer";
import { QuizverseLogo } from "../components/QuizverseLogo";
import { useToast } from "../context/ToastContext";
import { useBrowserProctor } from "../hooks/useBrowserProctor";
import { useWebcamProctor } from "../hooks/useWebcamProctor";
import { ApiError, apiRequest } from "../services/api";
import type { AnswerRecordState, ExamResult, ExamSessionState, QuestionPublic, SaveAnswerResponse } from "../types";

export function LiveExamPage() {
  const { sessionId = "" } = useParams();
  const location = useLocation();
  const navigate = useNavigate();
  const { pushToast } = useToast();
  const navState = location.state as { initialSession?: ExamSessionState; webcamConsent?: boolean } | null;

  const [session, setSession] = useState<ExamSessionState | null>(navState?.initialSession || null);
  const [questions, setQuestions] = useState<QuestionPublic[]>(navState?.initialSession?.questions || []);
  const [answers, setAnswers] = useState<Record<string, AnswerRecordState>>(navState?.initialSession?.answers || {});
  const [currentIdx, setCurrentIdx] = useState(0);
  const [remainingSec, setRemainingSec] = useState<number>(navState?.initialSession?.remaining_seconds ?? 0);
  const [saveState, setSaveState] = useState<"saved" | "saving" | "error">("saved");
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [proctorAlert, setProctorAlert] = useState<string | null>(null);
  const [cameraWarningModal, setCameraWarningModal] = useState<{ count: number; max: number; message: string } | null>(null);
  const [cameraWarningCount, setCameraWarningCount] = useState<number>(0);
  const [isOnline, setIsOnline] = useState<boolean>(typeof navigator !== "undefined" ? navigator.onLine : true);
  const pendingQueueRef = useRef<Record<string, { selected: AnswerRecordState["selected_answer"]; marked: boolean; timeSpent: number }>>({});
  const questionEnterTsRef = useRef<number>(Date.now());
  const autoSubmittedRef = useRef<boolean>(false);

  // Fetch session from server on refresh/resume
  useEffect(() => {
    if (!sessionId) return;
    apiRequest<ExamSessionState>(`/exams/${sessionId}`)
      .then((data) => {
        if (data.status === "submitted" || data.status === "expired") {
          navigate(`/results/${sessionId}`, { replace: true });
          return;
        }
        setSession(data);
        setQuestions(data.questions);
        setAnswers(data.answers);
        setRemainingSec(data.remaining_seconds);
      })
      .catch((err) => {
        pushToast(err instanceof ApiError ? err.message : "Could not load examination session", "error");
        navigate("/dashboard");
      });
  }, [sessionId, navigate, pushToast]);

  const handleSubmitExam = useCallback(
    async (autoSubmitted = false, reason?: string) => {
      if (submitting || autoSubmittedRef.current) return;
      if (autoSubmitted) autoSubmittedRef.current = true;
      setSubmitting(true);
      try {
        await apiRequest<ExamResult>(`/exams/${sessionId}/submit`, {
          method: "POST",
          body: JSON.stringify({ auto_submitted: autoSubmitted, reason }),
        });
        if (document.fullscreenElement) {
          await document.exitFullscreen().catch(() => {});
        }
        navigate(`/results/${sessionId}`, { replace: true });
      } catch (err) {
        pushToast(err instanceof ApiError ? err.message : "Submission failed", "error");
        setSubmitting(false);
      }
    },
    [sessionId, submitting, navigate, pushToast]
  );

  // Countdown tick synced with server remaining_seconds
  useEffect(() => {
    if (!session || session.status !== "in_progress") return;
    const id = window.setInterval(() => {
      setRemainingSec((prev) => {
        if (prev <= 1) {
          window.clearInterval(id);
          void handleSubmitExam(true, "timer_expired");
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => window.clearInterval(id);
  }, [session, handleSubmitExam]);

  const handleForcedAutoSubmit = useCallback(
    async (reasonMessage: string) => {
      if (autoSubmittedRef.current) return;
      autoSubmittedRef.current = true;
      pushToast(reasonMessage, "error");
      if (document.fullscreenElement) {
        await document.exitFullscreen().catch(() => {});
      }
      navigate(`/results/${sessionId}`, { replace: true });
    },
    [navigate, pushToast, sessionId]
  );

  const handleCameraWarning = useCallback(
    (count: number, max: number, message: string) => {
      setCameraWarningCount(count);
      setCameraWarningModal({ count, max, message });
      setProctorAlert(message);
    },
    []
  );

  const proctoringEnabled = Boolean(session?.proctoring_policy?.enabled);
  const { violationCount, isFullscreen, riskScore, requestFullscreen } = useBrowserProctor({
    examSessionId: sessionId,
    enabled: proctoringEnabled && session?.status === "in_progress",
    fullscreenRequired: Boolean(session?.proctoring_policy?.fullscreen_required),
    onViolationAlert: (msg, action) => {
      setProctorAlert(msg);
      if (action === "auto_submit") {
        void handleSubmitExam(true, "high_risk_threshold_exceeded");
      }
    },
    onAutoSubmit: (reasonMsg) => {
      void handleForcedAutoSubmit(reasonMsg);
    },
    onCameraWarning: handleCameraWarning,
  });

  const webcamOn = Boolean(navState?.webcamConsent || session?.proctoring_policy?.webcam_required);
  const { videoRef, cameraActive, faceStatus, headPose, cameraError } = useWebcamProctor({
    examSessionId: sessionId,
    enabled: webcamOn && session?.status === "in_progress",
    consentGranted: true,
    intervalMs: 4500,
    onCameraWarning: handleCameraWarning,
    onAutoSubmit: (reasonMsg) => {
      void handleForcedAutoSubmit(reasonMsg);
    },
  });

  const currentQuestion = questions[currentIdx];

  const persistAnswer = useCallback(
    async (qid: string, selected: AnswerRecordState["selected_answer"], marked: boolean) => {
      setSaveState("saving");
      const elapsedSec = Math.max(1, Math.round((Date.now() - questionEnterTsRef.current) / 1000));
      setAnswers((prev) => ({
        ...prev,
        [qid]: {
          question_id: qid,
          selected_answer: selected,
          marked_for_review: marked,
          time_spent_sec: (prev[qid]?.time_spent_sec || 0) + elapsedSec,
        },
      }));
      questionEnterTsRef.current = Date.now();

      try {
        const res = await apiRequest<SaveAnswerResponse>(`/exams/${sessionId}/answers`, {
          method: "PUT",
          body: JSON.stringify({
            question_id: qid,
            selected_answer: selected ?? null,
            marked_for_review: marked,
            time_spent_sec: elapsedSec,
          }),
        });
        setRemainingSec(res.remaining_seconds);
        setSaveState("saved");
        delete pendingQueueRef.current[qid];
        if (res.adaptive_next_question) {
          setQuestions((prev) => {
            if (prev.some((q) => q.question_id === res.adaptive_next_question!.question_id)) return prev;
            return [...prev, res.adaptive_next_question!];
          });
        }
      } catch {
        setSaveState("error");
        pendingQueueRef.current[qid] = { selected, marked, timeSpent: elapsedSec };
      }
    },
    [sessionId]
  );

  // Network interruption monitoring + automatic queued answer flush when reconnected + unload warning
  useEffect(() => {
    if (!session || session.status !== "in_progress") return;

    const handleOffline = () => {
      setIsOnline(false);
      pushToast("Network connection interrupted. Answers are cached locally and will sync on reconnect.", "error");
    };
    const handleOnline = async () => {
      setIsOnline(true);
      const pendingEntries = Object.entries(pendingQueueRef.current);
      for (const [qid, item] of pendingEntries) {
        try {
          await apiRequest(`/exams/${sessionId}/answers`, {
            method: "PUT",
            body: JSON.stringify({
              question_id: qid,
              selected_answer: item.selected ?? null,
              marked_for_review: item.marked,
              time_spent_sec: item.timeSpent,
            }),
          });
          delete pendingQueueRef.current[qid];
          setSaveState("saved");
        } catch {
          // keep queued
        }
      }
      if (proctoringEnabled) {
        void apiRequest("/proctoring/browser-event", {
          method: "POST",
          body: JSON.stringify({ exam_session_id: sessionId, event_type: "network_interruption" }),
        }).catch(() => {});
      }
      pushToast("Network restored. Queued answers synchronized.", "success");
    };
    const handleBeforeUnload = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = "";
    };

    window.addEventListener("offline", handleOffline);
    window.addEventListener("online", handleOnline);
    window.addEventListener("beforeunload", handleBeforeUnload);
    return () => {
      window.removeEventListener("offline", handleOffline);
      window.removeEventListener("online", handleOnline);
      window.removeEventListener("beforeunload", handleBeforeUnload);
    };
  }, [session, sessionId, proctoringEnabled, pushToast]);

  const handleSelectAnswer = (val: string | number | string[]) => {
    if (!currentQuestion) return;
    const marked = answers[currentQuestion.question_id]?.marked_for_review ?? false;
    void persistAnswer(currentQuestion.question_id, val, marked);
  };

  const toggleMarkReview = () => {
    if (!currentQuestion) return;
    const existing = answers[currentQuestion.question_id];
    void persistAnswer(currentQuestion.question_id, existing?.selected_answer ?? null, !(existing?.marked_for_review ?? false));
  };

  const formatTimer = (secs: number) => {
    const m = Math.floor(secs / 60);
    const s = secs % 60;
    return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
  };

  if (!session || !currentQuestion) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 text-sm text-slate-500">
        Initializing secure examination environment...
      </div>
    );
  }

  const answeredCount = questions.filter((q) => {
    const v = answers[q.question_id]?.selected_answer;
    return v !== null && v !== undefined && v !== "" && (!Array.isArray(v) || v.length > 0);
  }).length;

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      {/* Top Distraction-Free Exam Header */}
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white px-4 py-3 sm:px-6">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4">
          <div className="flex items-center gap-4 min-w-0">
            <QuizverseLogo compact />
            <div className="min-w-0">
              <h1 className="truncate text-sm font-semibold text-slate-900">{session.assessment_title}</h1>
              <p className="text-xs text-slate-500 capitalize">
                Mode: {session.exam_mode} · Progress: {answeredCount}/{session.total_questions}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <span className="hidden sm:inline-flex items-center gap-1.5 text-xs text-slate-500">
              <Check className={`h-3.5 w-3.5 ${saveState === "saved" ? "text-emerald-600" : "text-amber-500"}`} />
              {!isOnline ? "Offline (queued)" : saveState === "saving" ? "Saving..." : saveState === "error" ? "Sync pending" : "Saved"}
            </span>

            {!isFullscreen && session.proctoring_policy.fullscreen_required && (
              <button
                type="button"
                onClick={requestFullscreen}
                className="hidden sm:inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <Maximize2 className="h-3.5 w-3.5" />
                Fullscreen
              </button>
            )}

            <div
              data-testid="exam-timer"
              className={`inline-flex items-center gap-2 rounded-lg border px-3 py-1.5 font-mono text-sm font-semibold tabular-nums ${
                remainingSec < 120
                  ? "border-rose-300 bg-rose-50 text-rose-800"
                  : "border-slate-200 bg-slate-100 text-slate-900"
              }`}
            >
              <Clock className="h-4 w-4" />
              {formatTimer(remainingSec)}
            </div>

            <button
              type="button"
              onClick={() => setConfirmOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-blue-700 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-800"
            >
              <Send className="h-3.5 w-3.5" />
              Submit
            </button>
          </div>
        </div>
      </header>

      {proctorAlert && (
        <div className="border-b border-amber-200 bg-amber-50 px-4 py-2 text-xs text-amber-900 flex items-center justify-center gap-2">
          <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
          <span>{proctorAlert} (Incidents logged: {violationCount})</span>
        </div>
      )}

      <main className="mx-auto grid w-full max-w-7xl flex-1 grid-cols-1 gap-6 px-4 py-6 sm:px-6 lg:grid-cols-12">
        {/* Main Question Area */}
        <section className="lg:col-span-8 flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-6 sm:p-8">
          <div>
            <div className="mb-4 flex items-center justify-between border-b border-slate-100 pb-3">
              <span className="font-mono text-xs font-semibold text-slate-500">
                QUESTION {currentIdx + 1} OF {session.total_questions}
              </span>
              <button
                type="button"
                onClick={toggleMarkReview}
                className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1 text-xs font-medium ${
                  answers[currentQuestion.question_id]?.marked_for_review
                    ? "border-amber-300 bg-amber-50 text-amber-900"
                    : "border-slate-200 text-slate-600 hover:bg-slate-50"
                }`}
              >
                <Bookmark className="h-3.5 w-3.5" />
                {answers[currentQuestion.question_id]?.marked_for_review ? "Marked for Review" : "Mark for Review"}
              </button>
            </div>

            <QuestionRenderer
              question={currentQuestion}
              value={answers[currentQuestion.question_id]?.selected_answer}
              onChange={handleSelectAnswer}
            />
          </div>

          <div className="mt-8 flex items-center justify-between border-t border-slate-100 pt-5">
            <button
              type="button"
              disabled={currentIdx === 0}
              onClick={() => {
                questionEnterTsRef.current = Date.now();
                setCurrentIdx((i) => Math.max(0, i - 1));
              }}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-40"
            >
              Previous
            </button>
            <button
              type="button"
              disabled={currentIdx >= questions.length - 1}
              onClick={() => {
                questionEnterTsRef.current = Date.now();
                setCurrentIdx((i) => Math.min(questions.length - 1, i + 1));
              }}
              className="rounded-lg bg-slate-900 px-5 py-2 text-sm font-semibold text-white hover:bg-slate-800 disabled:opacity-40"
            >
              Next Question
            </button>
          </div>
        </section>

        {/* Right Side Question Palette & Proctoring Status */}
        <aside className="lg:col-span-4 space-y-5">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-4">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500">Question Navigator</h2>
            <div className="grid grid-cols-5 gap-2">
              {questions.map((q, idx) => {
                const ans = answers[q.question_id];
                const hasVal =
                  ans?.selected_answer !== null &&
                  ans?.selected_answer !== undefined &&
                  ans?.selected_answer !== "" &&
                  (!Array.isArray(ans?.selected_answer) || ans.selected_answer.length > 0);
                const isMarked = Boolean(ans?.marked_for_review);
                const isCurrent = idx === currentIdx;

                let cls = "border-slate-200 bg-white text-slate-700 hover:bg-slate-50";
                if (isMarked) cls = "border-amber-300 bg-amber-50 text-amber-900";
                else if (hasVal) cls = "border-emerald-300 bg-emerald-50 text-emerald-900";
                if (isCurrent) cls += " ring-2 ring-blue-600";

                return (
                  <button
                    key={q.question_id}
                    type="button"
                    onClick={() => {
                      questionEnterTsRef.current = Date.now();
                      setCurrentIdx(idx);
                    }}
                    className={`h-9 rounded-lg border font-mono text-xs font-semibold transition-all ${cls}`}
                  >
                    {idx + 1}
                  </button>
                );
              })}
            </div>
            <div className="flex flex-wrap gap-3 pt-2 text-[11px] text-slate-500 border-t border-slate-100">
              <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded bg-emerald-200 border border-emerald-400" /> Answered</span>
              <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded bg-amber-200 border border-amber-400" /> Review</span>
              <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded bg-white border border-slate-300" /> Unanswered</span>
            </div>
          </div>

          {proctoringEnabled && (
            <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3">
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-600">
                  <Camera className="h-3.5 w-3.5 text-blue-700" />
                  Integrity Telemetry
                </span>
                <span className="font-mono text-xs text-slate-500">Risk: {riskScore}</span>
              </div>
              {webcamOn && (
                <div className="space-y-2">
                  <div className="aspect-video overflow-hidden rounded-lg border border-slate-200 bg-slate-900">
                    <video ref={videoRef} muted playsInline className="h-full w-full object-cover" />
                  </div>
                  <div className="flex justify-between text-[11px] text-slate-600">
                    <span>Camera: {cameraActive ? "Active" : cameraError || "Connecting"}</span>
                    <span>Face: {faceStatus.replace(/_/g, " ")} ({headPose.replace(/_/g, " ")})</span>
                  </div>
                </div>
              )}
              <p className="text-[11px] text-slate-500">
                Browser guard active · {violationCount} notice(s) · Camera warnings: {cameraWarningCount}/{session.proctoring_policy.max_camera_warnings ?? 3}
              </p>
            </div>
          )}
        </aside>
      </main>

      {/* Camera Malpractice Warning Modal (Warnings 1 & 2 before auto-cancel at 3) */}
      {cameraWarningModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <div
            role="alertdialog"
            aria-modal="true"
            className="w-full max-w-md rounded-2xl border-2 border-rose-300 bg-white p-6 shadow-2xl space-y-4"
          >
            <div className="flex items-start gap-3">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-rose-100 text-rose-700">
                <AlertTriangle className="h-5 w-5" />
              </div>
              <div>
                <span className="inline-block rounded bg-rose-100 px-2 py-0.5 font-mono text-xs font-semibold text-rose-800">
                  WARNING {cameraWarningModal.count} OF {cameraWarningModal.max}
                </span>
                <h2 className="mt-1 text-base font-bold text-slate-900">Camera Proctoring Warning</h2>
                <p className="mt-1 text-sm text-slate-700 leading-relaxed">{cameraWarningModal.message}</p>
              </div>
            </div>
            <div className="flex justify-end pt-2">
              <button
                type="button"
                onClick={() => setCameraWarningModal(null)}
                className="rounded-lg bg-rose-700 px-4 py-2 text-xs font-semibold text-white hover:bg-rose-800"
              >
                Acknowledge &amp; Continue Exam
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Submit Confirmation Modal */}
      {confirmOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-xl space-y-4">
            <h2 className="text-lg font-bold text-slate-900">Submit Examination?</h2>
            <p className="text-sm text-slate-600">
              You have answered <strong>{answeredCount}</strong> of <strong>{session.total_questions}</strong> questions.
              Once submitted, answers cannot be edited.
            </p>
            <div className="flex justify-end gap-3 pt-2">
              <button
                type="button"
                onClick={() => setConfirmOpen(false)}
                className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Return to Exam
              </button>
              <button
                type="button"
                disabled={submitting}
                onClick={() => handleSubmitExam(false, "user_submitted")}
                className="rounded-lg bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60"
              >
                {submitting ? "Scoring..." : "Confirm Submit"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
