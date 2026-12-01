import { useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { Camera, CheckCircle2, ShieldCheck, AlertTriangle } from "lucide-react";
import { DashboardLayout } from "../layouts/DashboardLayout";
import { useToast } from "../context/ToastContext";
import { ApiError, apiRequest } from "../services/api";
import type { ExamSessionState, ProctoringPolicy } from "../types";

interface PendingExamConfig {
  assessment_id?: string;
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
      webcam_required: false,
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

  const [consentAccepted, setConsentAccepted] = useState(false);
  const [cameraPermission, setCameraPermission] = useState<"idle" | "granted" | "denied">("idle");
  const [cameraVerified, setCameraVerified] = useState(false);
  const [checkMsg, setCheckMsg] = useState<string>("");
  const [checking, setChecking] = useState(false);
  const [starting, setStarting] = useState(false);

  useEffect(() => {
    return () => {
      streamRef.current?.getTracks().forEach((t) => t.stop());
    };
  }, []);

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
      }>("/proctoring/camera-check", {
        method: "POST",
        body: JSON.stringify({ frame_base64: b64 }),
      });
      setCameraVerified(res.camera_ok);
      setCheckMsg(`${res.message} (Detected faces: ${res.faces_detected})`);
    } catch (err) {
      setCheckMsg(err instanceof ApiError ? err.message : "Camera check failed.");
    } finally {
      setChecking(false);
    }
  };

  const handleStartExam = async () => {
    if (!consentAccepted) {
      pushToast("Please acknowledge the examination instructions and consent statement.", "error");
      return;
    }
    if (config.proctoring_policy.webcam_required && !cameraVerified) {
      pushToast("Please complete the live camera & face check before launching.", "error");
      return;
    }
    setStarting(true);
    const clientDevice = window.innerWidth < 768 ? "mobile" : window.innerWidth < 1024 ? "tablet" : "desktop";
    try {
      const session = await apiRequest<ExamSessionState>("/exams/start", {
        method: "POST",
        body: JSON.stringify({
          assessment_id: config.assessment_id || null,
          category: config.category,
          subcategory: config.subcategory || null,
          difficulty: config.difficulty,
          question_count: config.question_count,
          duration_minutes: config.duration_minutes,
          exam_mode: config.exam_mode,
          proctoring_consent: consentAccepted,
          webcam_enabled: cameraPermission === "granted",
          client_device_type: clientDevice,
        }),
      });
      streamRef.current?.getTracks().forEach((t) => t.stop());
      navigate(`/exam/${session.session_id}`, {
        state: { initialSession: session, webcamConsent: cameraPermission === "granted" && consentAccepted },
      });
    } catch (err) {
      if (err instanceof ApiError && err.status === 409 && typeof err.detail === "object" && err.detail && "active_session_id" in err.detail) {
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
      <div className="max-w-4xl space-y-6">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Pre-Examination Instructions &amp; System Check</h1>
          <p className="text-sm text-slate-600">{config.assessment_title}</p>
        </div>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="lg:col-span-7 rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
              <ShieldCheck className="h-4 w-4 text-blue-700" />
              Examination Policy &amp; Transparency
            </div>
            <ul className="space-y-2.5 text-sm text-slate-600 list-disc pl-5">
              <li>Duration: <strong>{config.duration_minutes} minutes</strong> · Questions: <strong>{config.question_count}</strong> · Mode: <strong className="capitalize">{config.exam_mode}</strong>.</li>
              <li>The countdown timer is controlled strictly by the server and will auto-submit upon expiry.</li>
              <li><strong>Strict Tab-Switch Rule:</strong> Switching browser tabs or minimizing the exam window will immediately end and auto-submit your examination.</li>
              <li><strong>Camera Malpractice Warnings:</strong> If webcam malpractice is detected (multiple faces, missing face, electronic device, or camera obstruction), on-screen warnings will be issued; reaching {config.proctoring_policy.max_camera_warnings ?? 3} warnings cancels and auto-submits the exam.</li>
              <li>Every answer selection is autosaved. Webcam frames are processed ephemerally in memory by OpenCV/MediaPipe—raw video is never stored continuously.</li>
            </ul>

            <label className="mt-4 flex items-start gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4 cursor-pointer">
              <input
                type="checkbox"
                checked={consentAccepted}
                onChange={(e) => setConsentAccepted(e.target.checked)}
                className="mt-1 h-4 w-4 rounded border-slate-300 text-blue-700"
              />
              <span className="text-xs text-slate-700 leading-relaxed">
                I have read the examination guidelines and monitoring policy, and I give informed consent to begin this session.
              </span>
            </label>
          </div>

          {/* Camera Check Panel */}
          <div className="lg:col-span-5 rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
            <div className="flex items-center justify-between">
              <span className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                <Camera className="h-4 w-4 text-blue-700" />
                Camera Device Check
              </span>
              <span className="text-xs font-medium text-slate-500">
                {config.proctoring_policy.webcam_required ? "Required" : "Optional"}
              </span>
            </div>

            <div className="aspect-video w-full overflow-hidden rounded-xl border border-slate-200 bg-slate-900 flex items-center justify-center">
              <video ref={videoRef} muted playsInline className={`h-full w-full object-cover ${cameraPermission === "granted" ? "block" : "hidden"}`} />
              {cameraPermission !== "granted" && (
                <p className="px-4 text-center text-xs text-slate-400">
                  Camera preview is off. Click "Enable Camera Preview" to test webcam &amp; lighting.
                </p>
              )}
            </div>

            {checkMsg && (
              <div className={`flex items-start gap-2 rounded-lg p-3 text-xs ${cameraVerified ? "bg-emerald-50 text-emerald-900 border border-emerald-200" : "bg-amber-50 text-amber-900 border border-amber-200"}`}>
                {cameraVerified ? <CheckCircle2 className="h-4 w-4 shrink-0 mt-0.5" /> : <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />}
                <span>{checkMsg}</span>
              </div>
            )}

            <div className="flex flex-col gap-2">
              {cameraPermission !== "granted" ? (
                <button
                  type="button"
                  onClick={requestCameraPreview}
                  className="w-full rounded-lg border border-slate-300 bg-white py-2 text-xs font-semibold text-slate-800 hover:bg-slate-50"
                >
                  Enable Camera Preview
                </button>
              ) : (
                <button
                  type="button"
                  disabled={checking}
                  onClick={runLiveCvCheck}
                  className="w-full rounded-lg border border-blue-700 bg-blue-50 py-2 text-xs font-semibold text-blue-800 hover:bg-blue-100"
                >
                  {checking ? "Analyzing frame..." : "Verify Face & Lighting"}
                </button>
              )}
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
            className="rounded-lg bg-blue-700 px-6 py-2.5 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60"
          >
            {starting ? "Starting Session..." : "Begin Examination"}
          </button>
        </div>
      </div>
    </DashboardLayout>
  );
}
