import { useCallback, useEffect, useRef, useState } from "react";
import { apiRequest } from "../services/api";

interface WebcamProctorOptions {
  examSessionId: string;
  enabled: boolean;
  consentGranted: boolean;
  intervalMs?: number;
  onRiskUpdate?: (riskScore: number, riskLevel: string) => void;
  onCameraWarning?: (count: number, max: number, message: string) => void;
  onCameraLockChange?: (locked: boolean, reason: string | null) => void;
  onAutoSubmit?: (reason: string) => void;
}

export function useWebcamProctor({
  examSessionId,
  enabled,
  consentGranted,
  intervalMs = 2500,
  onRiskUpdate,
  onCameraWarning,
  onCameraLockChange,
  onAutoSubmit,
}: WebcamProctorOptions) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const [cameraActive, setCameraActive] = useState(false);
  const [faceStatus, setFaceStatus] = useState<string>("initializing");
  const [headPose, setHeadPose] = useState<string>("unknown");
  const [cameraError, setCameraError] = useState<string | null>(null);
  const [cameraVerifiedPerson, setCameraVerifiedPerson] = useState<boolean>(!enabled);
  const [cameraLocked, setCameraLocked] = useState<boolean>(false);
  const [lockReason, setLockReason] = useState<string | null>(null);
  const [retryNonce, setRetryNonce] = useState(0);

  // Stabilize callback references so timer ticks do NOT restart camera & polling
  const onRiskUpdateRef = useRef(onRiskUpdate);
  const onCameraWarningRef = useRef(onCameraWarning);
  const onCameraLockChangeRef = useRef(onCameraLockChange);
  const onAutoSubmitRef = useRef(onAutoSubmit);
  const lastLocalCoverReportRef = useRef<number>(0);

  useEffect(() => {
    onRiskUpdateRef.current = onRiskUpdate;
    onCameraWarningRef.current = onCameraWarning;
    onCameraLockChangeRef.current = onCameraLockChange;
    onAutoSubmitRef.current = onAutoSubmit;
  }, [onRiskUpdate, onCameraWarning, onCameraLockChange, onAutoSubmit]);

  const updateLockState = useCallback((locked: boolean, reason: string | null) => {
    setCameraLocked(locked);
    setLockReason(reason);
    onCameraLockChangeRef.current?.(locked, reason);
  }, []);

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

  const checkLocalFrameCovered = useCallback((): boolean => {
    const video = videoRef.current;
    const stream = streamRef.current;
    const tracks = stream?.getVideoTracks() || [];
    if (!video || video.readyState < 2 || tracks.length === 0 || tracks.some((t) => !t.enabled || t.readyState !== "live" || t.muted)) {
      return true;
    }
    const canvas = document.createElement("canvas");
    canvas.width = 48;
    canvas.height = 36;
    const ctx = canvas.getContext("2d");
    if (!ctx) return false;
    ctx.drawImage(video, 0, 0, 48, 36);
    const data = ctx.getImageData(0, 0, 48, 36).data;
    let sum = 0;
    let sumSq = 0;
    const count = data.length / 4;
    for (let i = 0; i < data.length; i += 4) {
      const lum = 0.299 * data[i] + 0.587 * data[i + 1] + 0.114 * data[i + 2];
      sum += lum;
      sumSq += lum * lum;
    }
    const mean = sum / count;
    const variance = Math.max(0, sumSq / count - mean * mean);
    const std = Math.sqrt(variance);
    return mean < 16 || std < 7;
  }, []);

  const analyzeCurrentFrame = useCallback(async () => {
    if (!enabled || !consentGranted || !examSessionId) return;
    const frameB64 = captureFrameBase64();
    if (!frameB64) {
      updateLockState(true, "Waiting for active camera feed. Keep your webcam unblocked and centered on your face.");
      return;
    }
    try {
      const res = await apiRequest<{
        processed: boolean;
        camera_verified_person?: boolean;
        camera_locked?: boolean;
        camera_lock_reason?: string | null;
        risk_score?: number;
        risk_level?: string;
        camera_warning_count?: number;
        max_camera_warnings?: number;
        recommended_action?: string;
        warning_message?: string | null;
        auto_submitted?: boolean;
        analysis?: { face_status: string; head_pose: string; obstruction_detected?: boolean };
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
      const verified = Boolean(res.camera_verified_person);
      setCameraVerifiedPerson(verified);

      if (res.camera_locked || !verified) {
        updateLockState(
          true,
          res.camera_lock_reason ||
            "No visible candidate face in camera or lens obstructed. Uncover camera and keep your face centered to continue."
        );
      } else {
        updateLockState(false, null);
      }

      if (typeof res.risk_score === "number" && res.risk_level) {
        onRiskUpdateRef.current?.(res.risk_score, res.risk_level);
      }
      if (res.auto_submitted || res.recommended_action === "auto_submit") {
        onAutoSubmitRef.current?.(
          res.warning_message || "Maximum camera malpractice warnings exceeded. Examination cancelled and auto-submitted."
        );
        return;
      }
      if (res.recommended_action === "warning" && res.warning_message && typeof res.camera_warning_count === "number") {
        onCameraWarningRef.current?.(res.camera_warning_count, res.max_camera_warnings ?? 3, res.warning_message);
      }
    } catch {
      // Preserve lock accuracy without crashing UI on transient blip
    }
  }, [enabled, consentGranted, examSessionId, captureFrameBase64, updateLockState]);

  const retryCamera = useCallback(() => {
    setRetryNonce((n) => n + 1);
  }, []);

  useEffect(() => {
    if (!enabled || !consentGranted || !examSessionId) {
      updateLockState(false, null);
      setCameraVerifiedPerson(true);
      return;
    }

    let cancelled = false;
    let frameTimerId: number | undefined;
    let initTimerId: number | undefined;
    let localCheckTimerId: number | undefined;
    let consecutiveLocalCovered = 0;

    updateLockState(true, "Initializing webcam and verifying candidate presence on camera...");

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
            setCameraVerifiedPerson(false);
            setCameraError("Webcam stream disconnected or permission revoked.");
            updateLockState(true, "Camera disconnected. Reconnect your webcam showing your face to continue the examination.");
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
                  onAutoSubmitRef.current?.(res.warning_message || "Camera disconnected repeatedly. Examination cancelled and auto-submitted.");
                } else if (res.warning_message && typeof res.camera_warning_count === "number") {
                  onCameraWarningRef.current?.(res.camera_warning_count, res.max_camera_warnings ?? 3, res.warning_message);
                }
              })
              .catch(() => {});
          };
          track.onmute = () => {
            setCameraVerifiedPerson(false);
            updateLockState(true, "Camera feed is paused or blocked. Restore live camera visibility to continue.");
          };
        });

        // Fast first verification after video starts playing
        initTimerId = window.setTimeout(() => {
          void analyzeCurrentFrame();
        }, 700);

        // Fast local lens-cover detector every 1000ms
        localCheckTimerId = window.setInterval(() => {
          if (cancelled) return;
          const covered = checkLocalFrameCovered();
          if (covered) {
            consecutiveLocalCovered += 1;
            if (consecutiveLocalCovered >= 2) {
              setCameraVerifiedPerson(false);
              updateLockState(true, "Camera lens appears covered or dark. Uncover your camera and keep your face visible to continue.");
              const now = Date.now();
              if (now - lastLocalCoverReportRef.current > 6000) {
                lastLocalCoverReportRef.current = now;
                void apiRequest<{
                  auto_submitted?: boolean;
                  camera_warning_count?: number;
                  max_camera_warnings?: number;
                  warning_message?: string | null;
                }>("/proctoring/browser-event", {
                  method: "POST",
                  body: JSON.stringify({
                    exam_session_id: examSessionId,
                    event_type: "camera_covered",
                    details: { source: "local_luminance_guard" },
                  }),
                })
                  .then((res) => {
                    if (res.auto_submitted) {
                      onAutoSubmitRef.current?.(res.warning_message || "Camera covered repeatedly. Examination cancelled and auto-submitted.");
                    } else if (res.warning_message && typeof res.camera_warning_count === "number") {
                      onCameraWarningRef.current?.(res.camera_warning_count, res.max_camera_warnings ?? 3, res.warning_message);
                    }
                  })
                  .catch(() => {});
              }
            }
          } else {
            consecutiveLocalCovered = 0;
          }
        }, 1000);

        // Full CV verification loop
        frameTimerId = window.setInterval(() => {
          void analyzeCurrentFrame();
        }, intervalMs);
      } catch {
        setCameraActive(false);
        setCameraVerifiedPerson(false);
        setCameraError("Camera access unavailable or denied.");
        updateLockState(true, "Webcam access is mandatory to continue this exam. Allow camera permission and click Retry Camera.");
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
              onAutoSubmitRef.current?.(res.warning_message || "Camera permission denied repeatedly. Examination cancelled.");
            }
          })
          .catch(() => {});
      }
    }

    void initCamera();

    return () => {
      cancelled = true;
      if (initTimerId) window.clearTimeout(initTimerId);
      if (localCheckTimerId) window.clearInterval(localCheckTimerId);
      if (frameTimerId) window.clearInterval(frameTimerId);
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
      }
    };
  }, [enabled, consentGranted, examSessionId, intervalMs, retryNonce, checkLocalFrameCovered, analyzeCurrentFrame, updateLockState]);

  return {
    videoRef,
    cameraActive,
    faceStatus,
    headPose,
    cameraError,
    cameraVerifiedPerson,
    cameraLocked,
    lockReason,
    retryCamera,
    recheckNow: analyzeCurrentFrame,
  };
}
