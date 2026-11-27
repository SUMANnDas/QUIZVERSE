import { useCallback, useEffect, useRef, useState } from "react";
import { apiRequest } from "../services/api";

interface WebcamProctorOptions {
  examSessionId: string;
  enabled: boolean;
  consentGranted: boolean;
  intervalMs?: number;
  onRiskUpdate?: (riskScore: number, riskLevel: string) => void;
  onCameraWarning?: (count: number, max: number, message: string) => void;
  onAutoSubmit?: (reason: string) => void;
}

export function useWebcamProctor({
  examSessionId,
  enabled,
  consentGranted,
  intervalMs = 4500,
  onRiskUpdate,
  onCameraWarning,
  onAutoSubmit,
}: WebcamProctorOptions) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const [cameraActive, setCameraActive] = useState(false);
  const [faceStatus, setFaceStatus] = useState<string>("initializing");
  const [headPose, setHeadPose] = useState<string>("unknown");
  const [cameraError, setCameraError] = useState<string | null>(null);

  const captureFrameBase64 = useCallback((): string | null => {
    const video = videoRef.current;
    if (!video || video.readyState < 2) return null;
    const canvas = document.createElement("canvas");
    canvas.width = 480;
    canvas.height = 360;
    const ctx = canvas.getContext("2d");
    if (!ctx) return null;
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    return canvas.toDataURL("image/jpeg", 0.72);
  }, []);

  useEffect(() => {
    if (!enabled || !consentGranted || !examSessionId) return;

    let cancelled = false;
    let timerId: number | undefined;

    async function initCamera() {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ video: { width: 480, height: 360 }, audio: false });
        if (cancelled) {
          stream.getTracks().forEach((t) => t.stop());
          return;
        }
        streamRef.current = stream;
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          await videoRef.current.play().catch(() => {});
        }
        setCameraActive(true);
        setCameraError(null);

        stream.getVideoTracks().forEach((track) => {
          track.onended = () => {
            setCameraActive(false);
            setCameraError("Webcam stream disconnected or permission revoked.");
            void apiRequest<{
              auto_submitted?: boolean;
              camera_warning_count?: number;
              max_camera_warnings?: number;
              warning_message?: string | null;
            }>("/proctoring/browser-event", {
              method: "POST",
              body: JSON.stringify({ exam_session_id: examSessionId, event_type: "camera_permission_revoked" }),
            })
              .then((res) => {
                if (res.auto_submitted) {
                  onAutoSubmit?.(res.warning_message || "Camera disconnected repeatedly. Examination cancelled and auto-submitted.");
                } else if (res.warning_message && typeof res.camera_warning_count === "number") {
                  onCameraWarning?.(res.camera_warning_count, res.max_camera_warnings ?? 3, res.warning_message);
                }
              })
              .catch(() => {});
          };
        });

        timerId = window.setInterval(async () => {
          const frameB64 = captureFrameBase64();
          if (!frameB64) return;
          try {
            const res = await apiRequest<{
              processed: boolean;
              risk_score?: number;
              risk_level?: string;
              camera_warning_count?: number;
              max_camera_warnings?: number;
              recommended_action?: string;
              warning_message?: string | null;
              auto_submitted?: boolean;
              analysis?: { face_status: string; head_pose: string };
            }>("/proctoring/frame", {
              method: "POST",
              body: JSON.stringify({
                exam_session_id: examSessionId,
                frame_base64: frameB64,
                consent_granted: true,
              }),
            });
            if (res.analysis) {
              setFaceStatus(res.analysis.face_status);
              setHeadPose(res.analysis.head_pose);
            }
            if (typeof res.risk_score === "number" && res.risk_level) {
              onRiskUpdate?.(res.risk_score, res.risk_level);
            }
            if (res.auto_submitted || res.recommended_action === "auto_submit") {
              onAutoSubmit?.(
                res.warning_message || "Maximum camera malpractice warnings exceeded. Examination cancelled and auto-submitted."
              );
              return;
            }
            if (res.recommended_action === "warning" && res.warning_message && typeof res.camera_warning_count === "number") {
              onCameraWarning?.(res.camera_warning_count, res.max_camera_warnings ?? 3, res.warning_message);
            }
          } catch {
            // Keep proctoring non-fatal on transient hiccup
          }
        }, intervalMs);
      } catch {
        setCameraActive(false);
        setCameraError("Camera access unavailable or denied.");
      }
    }

    void initCamera();

    return () => {
      cancelled = true;
      if (timerId) window.clearInterval(timerId);
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
      }
    };
  }, [enabled, consentGranted, examSessionId, intervalMs, captureFrameBase64, onRiskUpdate, onCameraWarning, onAutoSubmit]);

  return { videoRef, cameraActive, faceStatus, headPose, cameraError };
}
