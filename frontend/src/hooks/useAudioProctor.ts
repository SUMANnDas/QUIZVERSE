import { useCallback, useEffect, useRef, useState } from "react";
import { apiRequest } from "../services/api";

interface AudioProctorOptions {
  examSessionId: string;
  enabled: boolean;
  consentGranted: boolean;
  modalPaused?: boolean;
  onAudioWarning?: (count: number, max: number, message: string) => void;
  onAutoSubmit?: (reason: string) => void;
}

export function useAudioProctor({
  examSessionId,
  enabled,
  consentGranted,
  modalPaused = false,
  onAudioWarning,
  onAutoSubmit,
}: AudioProctorOptions) {
  const [micActive, setMicActive] = useState(false);
  const [micError, setMicError] = useState<string | null>(null);
  const [audioLevel, setAudioLevel] = useState<number>(0);
  const [audioWarningCount, setAudioWarningCount] = useState<number>(0);
  const [maxAudioWarnings, setMaxAudioWarnings] = useState<number>(2);
  const [retryNonce, setRetryNonce] = useState(0);

  const streamRef = useRef<MediaStream | null>(null);
  const ctxRef = useRef<AudioContext | null>(null);
  const modalPausedRef = useRef(modalPaused);
  const cooldownUntilRef = useRef<number>(0);
  const onAudioWarningRef = useRef(onAudioWarning);
  const onAutoSubmitRef = useRef(onAutoSubmit);

  useEffect(() => {
    modalPausedRef.current = modalPaused;
  }, [modalPaused]);

  useEffect(() => {
    onAudioWarningRef.current = onAudioWarning;
    onAutoSubmitRef.current = onAutoSubmit;
  }, [onAudioWarning, onAutoSubmit]);

  const acknowledgeWarningCooldown = useCallback(() => {
    cooldownUntilRef.current = Date.now() + 5000;
  }, []);

  const retryMicrophone = useCallback(() => {
    setRetryNonce((n) => n + 1);
  }, []);

  useEffect(() => {
    if (!enabled || !consentGranted || !examSessionId) {
      setMicActive(false);
      return;
    }

    let cancelled = false;
    let pollId: number | undefined;
    let speechConsecutive = 0;
    let lastLevelUiTs = 0;

    async function initAudio() {
      try {
        if (!navigator.mediaDevices?.getUserMedia) {
          setMicError("Audio capture API unavailable in this browser.");
          return;
        }
        const stream = await navigator.mediaDevices.getUserMedia({
          audio: {
            echoCancellation: true,
            noiseSuppression: true,
            autoGainControl: true,
          },
          video: false,
        });
        if (cancelled) {
          stream.getTracks().forEach((t) => t.stop());
          return;
        }
        streamRef.current = stream;

        const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
        if (!AudioCtx) {
          setMicError("Web Audio API unsupported.");
          return;
        }
        const audioCtx = new AudioCtx();
        if (audioCtx.state === "suspended") {
          await audioCtx.resume().catch(() => {});
        }
        ctxRef.current = audioCtx;

        const source = audioCtx.createMediaStreamSource(stream);
        const analyser = audioCtx.createAnalyser();
        analyser.fftSize = 1024;
        analyser.smoothingTimeConstant = 0.55;
        source.connect(analyser);

        const timeBuf = new Float32Array(analyser.fftSize);
        const freqBuf = new Uint8Array(analyser.frequencyBinCount);
        const hzPerBin = audioCtx.sampleRate / analyser.fftSize;
        const speechBinStart = Math.max(1, Math.floor(300 / hzPerBin));
        const speechBinEnd = Math.min(freqBuf.length - 1, Math.ceil(3400 / hzPerBin));

        setMicActive(true);
        setMicError(null);

        stream.getAudioTracks().forEach((track) => {
          track.onended = () => {
            setMicActive(false);
            setMicError("Microphone stream disconnected or revoked.");
            void apiRequest<{
              auto_submitted?: boolean;
              audio_warning_count?: number;
              max_audio_warnings?: number;
              warning_message?: string | null;
            }>("/proctoring/browser-event", {
              method: "POST",
              body: JSON.stringify({ exam_session_id: examSessionId, event_type: "mic_permission_revoked" }),
            })
              .then((res) => {
                if (typeof res.audio_warning_count === "number") setAudioWarningCount(res.audio_warning_count);
                if (typeof res.max_audio_warnings === "number") setMaxAudioWarnings(res.max_audio_warnings);
                if (res.auto_submitted) {
                  onAutoSubmitRef.current?.(
                    res.warning_message || "Microphone revoked or sound repeated. Examination cancelled."
                  );
                } else if (res.warning_message && typeof res.audio_warning_count === "number") {
                  onAudioWarningRef.current?.(
                    res.audio_warning_count,
                    res.max_audio_warnings ?? 2,
                    res.warning_message
                  );
                }
              })
              .catch(() => {});
          };
        });

        pollId = window.setInterval(async () => {
          if (cancelled) return;
          analyser.getFloatTimeDomainData(timeBuf);
          analyser.getByteFrequencyData(freqBuf);

          let sumSq = 0;
          for (let i = 0; i < timeBuf.length; i++) {
            sumSq += timeBuf[i] * timeBuf[i];
          }
          const rms = Math.sqrt(sumSq / timeBuf.length);

          let vocalSum = 0;
          const vocalBins = Math.max(1, speechBinEnd - speechBinStart + 1);
          for (let b = speechBinStart; b <= speechBinEnd; b++) {
            vocalSum += freqBuf[b];
          }
          const vocalAvg = vocalSum / vocalBins;

          const now = Date.now();
          if (now - lastLevelUiTs >= 400) {
            lastLevelUiTs = now;
            setAudioLevel(Math.min(100, Math.round(rms * 550)));
          }

          if (modalPausedRef.current || now < cooldownUntilRef.current) {
            speechConsecutive = 0;
            return;
          }

          // Detect sustained background voice/sound in vocal range (~300Hz-3400Hz)
          const isSpeechFrame = (rms >= 0.032 && vocalAvg >= 18) || (rms >= 0.075 && vocalAvg >= 12);
          if (isSpeechFrame) {
            speechConsecutive += 1;
          } else {
            speechConsecutive = Math.max(0, speechConsecutive - 1);
          }

          if (speechConsecutive >= 3) {
            speechConsecutive = 0;
            cooldownUntilRef.current = now + 5500;
            try {
              const res = await apiRequest<{
                logged: boolean;
                auto_submitted?: boolean;
                recommended_action?: string;
                audio_warning_count?: number;
                max_audio_warnings?: number;
                warning_message?: string | null;
              }>("/proctoring/browser-event", {
                method: "POST",
                body: JSON.stringify({
                  exam_session_id: examSessionId,
                  event_type: "background_audio_detected",
                  details: {
                    rms: Number(rms.toFixed(4)),
                    vocal_energy: Math.round(vocalAvg),
                  },
                }),
              });
              if (typeof res.audio_warning_count === "number") setAudioWarningCount(res.audio_warning_count);
              if (typeof res.max_audio_warnings === "number") setMaxAudioWarnings(res.max_audio_warnings);

              if (res.auto_submitted || res.recommended_action === "auto_submit") {
                onAutoSubmitRef.current?.(
                  res.warning_message ||
                    "Background voice or sound detected again. Examination has been cancelled and auto-submitted."
                );
                return;
              }
              if (res.warning_message && typeof res.audio_warning_count === "number") {
                onAudioWarningRef.current?.(
                  res.audio_warning_count,
                  res.max_audio_warnings ?? 2,
                  res.warning_message
                );
              }
            } catch {
              // Non-blocking telemetry
            }
          }
        }, 200);
      } catch {
        setMicActive(false);
        setMicError("Microphone permission denied or unavailable.");
      }
    }

    void initAudio();

    return () => {
      cancelled = true;
      if (pollId) window.clearInterval(pollId);
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
      }
      if (ctxRef.current) {
        void ctxRef.current.close().catch(() => {});
        ctxRef.current = null;
      }
    };
  }, [enabled, consentGranted, examSessionId, retryNonce]);

  return {
    micActive,
    micError,
    audioLevel,
    audioWarningCount,
    maxAudioWarnings,
    acknowledgeWarningCooldown,
    retryMicrophone,
  };
}
