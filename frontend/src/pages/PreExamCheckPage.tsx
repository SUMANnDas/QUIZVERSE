import { useCallback, useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { AlertTriangle, Camera, CheckCircle2, Mic, ShieldCheck, Volume2 } from "lucide-react";
import { DashboardLayout } from "../layouts/DashboardLayout";
import { useToast } from "../context/ToastContext";
import { ApiError, apiRequest } from "../services/api";
import type { ExamSessionState, ProctoringPolicy } from "../types";

interface PendingExamConfig {
  assessment_id?: string;
  share_code?: string;
  assessment_title?: string;
  category: "general_knowledge" | "iq_reasoning";
  subcategory?: string | null;
  subcategories?: string[];
  difficulty: string;
  question_count: number;
  duration_minutes: number;
  exam_mode: "standard" | "adaptive" | "practice";
  proctoring_policy: ProctoringPolicy;
}

export function PreExamCheckPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const { pushToast } = useToast();
  const state = location.state as { config?: PendingExamConfig } | null;

  const config: PendingExamConfig = state?.config || {
    assessment_title: "General Knowledge Standard Assessment",
    category: "general_knowledge",
    difficulty: "mixed",
    question_count: 10,
    duration_minutes: 15,
    exam_mode: "standard",
    proctoring_policy: {
      enabled: true,
      webcam_required: true,
      require_camera_presence: true,
      audio_monitoring_required: true,
      max_audio_warnings: 2,
      desktop_only: false,
      fullscreen_required: true,
      auto_submit_on_tab_switch: true,
      max_camera_warnings: 3,
      max_tab_switches: 1,
      max_fullscreen_exits: 4,
      auto_submit_on_high_risk: false,
      high_risk_threshold: 85,
    },
  };

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const micStreamRef = useRef<MediaStream | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const micPollRef = useRef<number | undefined>(undefined);

  const [consentAccepted, setConsentAccepted] = useState(false);
  const [cameraPermission, setCameraPermission] = useState<"idle" | "granted" | "denied">("idle");
  const [cameraVerified, setCameraVerified] = useState(false);
  const [cameraCheckToken, setCameraCheckToken] = useState<string | null>(null);
  const [checkMsg, setCheckMsg] = useState<string>("");
  const [checking, setChecking] = useState(false);

  const [micPermission, setMicPermission] = useState<"idle" | "granted" | "denied">("idle");
  const [micVerified, setMicVerified] = useState(false);
  const [ambientLevel, setAmbientLevel] = useState(0);
  const [micMsg, setMicMsg] = useState("");
  const [starting, setStarting] = useState(false);

  const stopStreams = useCallback(() => {
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    if (micPollRef.current) window.clearInterval(micPollRef.current);
    micStreamRef.current?.getTracks().forEach((t) => t.stop());
    micStreamRef.current = null;
    if (audioCtxRef.current) {
      void audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }
  }, []);

  useEffect(() => {
    return () => {
      stopStreams();
    };
  }, [stopStreams]);

  const requestCameraPreview = async () => {
    setCheckMsg("");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { width: 480, height: 360 }, audio: false });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play().catch(() => {});
      }
      setCameraPermission("granted");
    } catch {
      setCameraPermission("denied");
      setCameraVerified(false);
      setCheckMsg("Webcam access was denied or no camera device was found.");
    }
  };

  const runLiveCvCheck = async () => {
    const video = videoRef.current;
    if (!video || video.readyState < 2) {
      setCheckMsg("Camera stream is still initializing. Wait a second and try again.");
      return;
    }
    setChecking(true);
    try {
      const canvas = document.createElement("canvas");
      canvas.width = 480;
      canvas.height = 360;
      const ctx = canvas.getContext("2d");
      ctx?.drawImage(video, 0, 0, canvas.width, canvas.height);
      const b64 = canvas.toDataURL("image/jpeg", 0.8);

      const res = await apiRequest<{
        camera_ok: boolean;
        faces_detected: number;
        lighting_ok: boolean;
        message: string;
        camera_check_token?: string | null;
      }>("/proctoring/camera-check", {
        method: "POST",
        body: JSON.stringify({ frame_base64: b64 }),
      });
      setCameraVerified(res.camera_ok);
      setCameraCheckToken(res.camera_check_token || null);
      setCheckMsg(`${res.message} (Detected faces: ${res.faces_detected})`);
    } catch (err) {
      setCheckMsg(err instanceof ApiError ? err.message : "Camera check failed.");
    } finally {
      setChecking(false);
    }
  };

  const requestMicCheck = async () => {
    setMicMsg("");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true },
        video: false,
      });
      micStreamRef.current = stream;
      const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      const audioCtx = new AudioCtx();
      audioCtxRef.current = audioCtx;
      const source = audioCtx.createMediaStreamSource(stream);
      const analyser = audioCtx.createAnalyser();
      analyser.fftSize = 512;
      source.connect(analyser);
      const buf = new Float32Array(analyser.fftSize);

      setMicPermission("granted");
      setMicVerified(true);
      setMicMsg("Microphone active. Keep your environment silent during the exam.");

      if (micPollRef.current) window.clearInterval(micPollRef.current);
      micPollRef.current = window.setInterval(() => {
        analyser.getFloatTimeDomainData(buf);
        let sq = 0;
        for (let i = 0; i < buf.length; i++) sq += buf[i] * buf[i];
        const rms = Math.sqrt(sq / buf.length);
        setAmbientLevel(Math.min(100, Math.round(rms * 550)));
      }, 250);
    } catch {
      setMicPermission("denied");
      setMicVerified(false);
      setMicMsg("Microphone access denied or missing. Audio proctoring monitors background speech.");
    }
  };

  const proctoringActive = Boolean(config.proctoring_policy.enabled);
  const webcamMustPass = Boolean(config.proctoring_policy.webcam_required);
  const micMustPass = Boolean(proctoringActive && config.proctoring_policy.audio_monitoring_required !== false);

  const handleStartExam = async () => {
    if (!consentAccepted) {
      pushToast("Please acknowledge the examination instructions and consent statement.", "error");
      return;
    }
    if (webcamMustPass && (!cameraVerified || !cameraCheckToken)) {
      pushToast("Please enable your webcam and pass Verify Face & Lighting before launching.", "error");
      return;
    }
    if (micMustPass && !micVerified) {
      pushToast("Please enable and verify your microphone for background audio safety before launching.", "error");
      return;
    }
    setStarting(true);
    const clientDevice = window.innerWidth < 768 ? "mobile" : window.innerWidth < 1024 ? "tablet" : "desktop";
    try {
      const session = await apiRequest<ExamSessionState>("/exams/start", {
        method: "POST",
        body: JSON.stringify({
          assessment_id: config.assessment_id || null,
          share_code: config.share_code || null,
          category: config.category,
          subcategory: config.subcategory || null,
          difficulty: config.difficulty,
          question_count: config.question_count,
          duration_minutes: config.duration_minutes,
          exam_mode: config.exam_mode,
          proctoring_consent: consentAccepted,
          webcam_enabled: cameraPermission === "granted",
          mic_enabled: micPermission === "granted",
          camera_check_token: cameraCheckToken,
          client_device_type: clientDevice,
        }),
      });
      stopStreams();
      navigate(`/exam/${session.session_id}`, {
        state: {
          initialSession: session,
          webcamConsent: cameraPermission === "granted" && consentAccepted,
          micConsent: micPermission === "granted" && consentAccepted,
        },
      });
    } catch (err) {
      if (
        err instanceof ApiError &&
        err.status === 409 &&
        typeof err.detail === "object" &&
        err.detail &&
        "active_session_id" in err.detail
      ) {
        const activeId = String((err.detail as { active_session_id: string }).active_session_id);
        pushToast("Resuming your active examination session.", "info");
        navigate(`/exam/${activeId}`);
        return;
      }
      pushToast(err instanceof ApiError ? err.message : "Unable to start examination", "error");
    } finally {
      setStarting(false);
    }
  };

  return (
    <DashboardLayout>
      <div className="max-w-5xl space-y-6">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Pre-Examination Safety &amp; System Verification</h1>
          <p className="text-sm text-slate-600">{config.assessment_title}</p>
        </div>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="lg:col-span-6 rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
              <ShieldCheck className="h-4 w-4 text-blue-700" />
              Examination Integrity &amp; Safety Rules
            </div>
            <ul className="space-y-2.5 text-sm text-slate-600 list-disc pl-5">
              <li>
                Duration: <strong>{config.duration_minutes} minutes</strong> · Questions: <strong>{config.question_count}</strong> · Mode:{" "}
                <strong className="capitalize">{config.exam_mode}</strong>.
              </li>
              <li>Server controls the authoritative countdown timer and auto-submits upon expiry.</li>
              <li>
                <strong>Strict Tab-Switch Rule:</strong> Switching tabs or minimizing immediately ends and submits the examination.
              </li>
              <li>
                <strong>Mandatory Live Camera Presence:</strong> A live verified person must remain visible at all times. Covering the lens or leaving camera view{" "}
                <strong className="text-slate-900">pauses &amp; locks exam continuation</strong> immediately ({config.proctoring_policy.max_camera_warnings ?? 3} camera warnings cancels the exam).
              </li>
              <li>
                <strong>Background Sound &amp; Voice Guard:</strong>{" "}
                <strong className="text-slate-900">1st background speech/sound</strong> shows an immediate warning popup;{" "}
                <strong className="text-rose-700">2nd violation cancels the exam immediately</strong>.
              </li>
              <li>Every answer selection autosaves. Frames are processed transiently in memory without continuous raw video storage.</li>
            </ul>

            <label className="mt-4 flex items-start gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4 cursor-pointer">
              <input
                type="checkbox"
                checked={consentAccepted}
                onChange={(e) => setConsentAccepted(e.target.checked)}
                className="mt-1 h-4 w-4 rounded border-slate-300 text-blue-700"
              />
              <span className="text-xs text-slate-700 leading-relaxed">
                I acknowledge all integrity safeguards (live single-face camera presence, microphone sound guard, fullscreen &amp; tab guard) and give informed consent to begin.
              </span>
            </label>
          </div>

          {/* Camera + Microphone Verification Column */}
          <div className="lg:col-span-6 space-y-5">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3.5">
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                  <Camera className="h-4 w-4 text-blue-700" />
                  1. Camera &amp; Face Presence Check
                </span>
                <span className={`rounded-md px-2 py-0.5 text-[11px] font-semibold ${cameraVerified ? "bg-emerald-50 text-emerald-700" : webcamMustPass ? "bg-amber-50 text-amber-800" : "bg-slate-100 text-slate-600"}`}>
                  {cameraVerified ? "Verified" : webcamMustPass ? "Required" : "Optional"}
                </span>
              </div>

              <div className="aspect-video w-full overflow-hidden rounded-xl border border-slate-200 bg-slate-900 flex items-center justify-center">
                <video ref={videoRef} muted playsInline className={`h-full w-full object-cover ${cameraPermission === "granted" ? "block" : "hidden"}`} />
                {cameraPermission !== "granted" && (
                  <p className="px-4 text-center text-xs text-slate-400">
                    Camera preview is off. Enable camera preview and verify your face is visible.
                  </p>
                )}
              </div>

              {checkMsg && (
                <div className={`flex items-start gap-2 rounded-lg p-2.5 text-xs ${cameraVerified ? "bg-emerald-50 text-emerald-900 border border-emerald-200" : "bg-amber-50 text-amber-900 border border-amber-200"}`}>
                  {cameraVerified ? <CheckCircle2 className="h-4 w-4 shrink-0 mt-0.5" /> : <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />}
                  <span>{checkMsg}</span>
                </div>
              )}

              <div className="flex flex-col gap-2 sm:flex-row">
                {cameraPermission !== "granted" ? (
                  <button
                    type="button"
                    onClick={requestCameraPreview}
                    className="w-full rounded-lg bg-slate-900 py-2.5 text-xs font-semibold text-white hover:bg-slate-800"
                  >
                    Enable Camera Preview
                  </button>
                ) : (
                  <button
                    type="button"
                    disabled={checking}
                    onClick={runLiveCvCheck}
                    className="w-full rounded-lg bg-blue-700 py-2.5 text-xs font-semibold text-white hover:bg-blue-800 disabled:opacity-60"
                  >
                    {checking ? "Analyzing live frame..." : cameraVerified ? "Re-verify Face & Lighting" : "Verify Face & Lighting"}
                  </button>
                )}
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3">
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                  <Mic className="h-4 w-4 text-blue-700" />
                  2. Microphone &amp; Silence Check
                </span>
                <span className={`rounded-md px-2 py-0.5 text-[11px] font-semibold ${micVerified ? "bg-emerald-50 text-emerald-700" : micMustPass ? "bg-amber-50 text-amber-800" : "bg-slate-100 text-slate-600"}`}>
                  {micVerified ? "Active" : micMustPass ? "Required" : "Optional"}
                </span>
              </div>

              {micPermission === "granted" && (
                <div className="space-y-1.5">
                  <div className="flex items-center justify-between text-[11px] text-slate-600">
                    <span className="inline-flex items-center gap-1">
                      <Volume2 className="h-3.5 w-3.5 text-blue-700" />
                      Ambient Audio Level
                    </span>
                    <span className="font-mono font-semibold">{ambientLevel > 25 ? "Sound detected" : "Quiet"} ({ambientLevel}%)</span>
                  </div>
                  <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                    <div
                      className={`h-full transition-all duration-150 ${ambientLevel > 25 ? "bg-amber-500" : "bg-emerald-600"}`}
                      style={{ width: `${Math.max(4, ambientLevel)}%` }}
                    />
                  </div>
                </div>
              )}

              {micMsg && (
                <div className={`flex items-start gap-2 rounded-lg p-2.5 text-xs ${micVerified ? "bg-emerald-50 text-emerald-900 border border-emerald-200" : "bg-amber-50 text-amber-900 border border-amber-200"}`}>
                  {micVerified ? <CheckCircle2 className="h-4 w-4 shrink-0 mt-0.5" /> : <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />}
                  <span>{micMsg}</span>
                </div>
              )}

              <button
                type="button"
                onClick={requestMicCheck}
                className={`w-full rounded-lg py-2.5 text-xs font-semibold transition-colors ${
                  micVerified
                    ? "border border-emerald-300 bg-emerald-50 text-emerald-800 hover:bg-emerald-100"
                    : "bg-slate-900 text-white hover:bg-slate-800"
                }`}
              >
                {micVerified ? "Microphone Verified — Recheck Quiet Room" : "Enable Microphone & Check Silence"}
              </button>
            </div>
          </div>
        </div>

        <div className="flex justify-between items-center pt-2">
          <button
            type="button"
            onClick={() => navigate(-1)}
            className="rounded-lg border border-slate-300 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Back
          </button>
          <button
            type="button"
            disabled={starting}
            onClick={handleStartExam}
            className="rounded-lg bg-slate-900 px-6 py-2.5 text-sm font-semibold text-white hover:bg-slate-800 disabled:opacity-60"
          >
            {starting ? "Starting Session..." : "Begin Examination"}
          </button>
        </div>
      </div>
    </DashboardLayout>
  );
}
