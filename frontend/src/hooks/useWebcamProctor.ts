import { useCallback, useEffect, useRef, useState } from "react";
import { apiRequest } from "../services/api";

interface WebcamProctorOptions {
  examSessionId: string;
  enabled: boolean;
  consentGranted: boolean;
  intervalMs?: number;
  onRiskUpdate?: (riskScore: number, riskLevel: string) => void;
}

export function useWebcamProctor({
  examSessionId,
  enabled,
  consentGranted,
  intervalMs = 5000,
  onRiskUpdate,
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
            void apiRequest("/proctoring/browser-event", {
              method: "POST",
              body: JSON.stringify({ exam_session_id: examSessionId, event_type: "camera_permission_revoked" }),
            }).catch(() => {});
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
  }, [enabled, consentGranted, examSessionId, intervalMs, captureFrameBase64, onRiskUpdate]);

  return { videoRef, cameraActive, faceStatus, headPose, cameraError };
}
