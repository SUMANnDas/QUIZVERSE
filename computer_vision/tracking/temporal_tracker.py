"""Temporal state tracking and event deduplication for CV proctoring sessions."""

from dataclasses import dataclass, field
import threading
import time
from typing import Dict, List, Optional
import numpy as np

from computer_vision.models.schemas import CVConfig, CVEvent


@dataclass
class SessionCVState:
    consecutive_no_face: int = 0
    consecutive_away_head: int = 0
    consecutive_away_gaze: int = 0
    last_face_present: Optional[bool] = None
    prev_gray_thumb: Optional[np.ndarray] = None
    last_event_emit_ts: Dict[str, float] = field(default_factory=dict)
    last_seen_ts: float = field(default_factory=time.monotonic)


class TemporalProctorTracker:
    """Thread-safe tracker for per-session face transitions, prolonged absences, and deduplication."""

    def __init__(self, config: CVConfig, cooldown_seconds: float = 4.0, session_ttl_seconds: float = 7200.0) -> None:
        self.config = config
        self.cooldown_seconds = cooldown_seconds
        self.session_ttl_seconds = session_ttl_seconds
        self._sessions: Dict[str, SessionCVState] = {}
        self._lock = threading.Lock()

    def get_state(self, session_id: str) -> SessionCVState:
        now = time.monotonic()
        with self._lock:
            if len(self._sessions) > 1000:
                stale = [sid for sid, st in self._sessions.items() if now - st.last_seen_ts > self.session_ttl_seconds]
                for sid in stale:
                    self._sessions.pop(sid, None)
            if session_id not in self._sessions:
                self._sessions[session_id] = SessionCVState(last_seen_ts=now)
            else:
                self._sessions[session_id].last_seen_ts = now
            return self._sessions[session_id]

    def clear_session(self, session_id: str) -> None:
        with self._lock:
            self._sessions.pop(session_id, None)

    def _can_emit(self, state: SessionCVState, event_type: str) -> bool:
        now = time.monotonic()
        last = state.last_event_emit_ts.get(event_type, 0.0)
        if now - last >= self.cooldown_seconds:
            state.last_event_emit_ts[event_type] = now
            return True
        return False

    def evaluate_transitions(
        self,
        session_id: str,
        camera_ok: bool,
        obstruction_detected: bool,
        frozen_detected: bool,
        face_count: int,
        head_pose: str,
        gaze_status: str,
        devices_detected: List[dict],
    ) -> List[CVEvent]:
        state = self.get_state(session_id)
        events: List[CVEvent] = []

        if not camera_ok or obstruction_detected or frozen_detected:
            if self._can_emit(state, "camera_interruption"):
                events.append(
                    CVEvent(
                        event_type="camera_interruption",
                        severity="medium",
                        details={
                            "obstruction_detected": obstruction_detected,
                            "frozen_detected": frozen_detected,
                            "camera_ok": camera_ok,
                        },
                    )
                )
            return events

        # Face presence transitions
        if face_count == 0:
            state.consecutive_no_face += 1
            if state.last_face_present is True and self._can_emit(state, "face_disappeared"):
                events.append(CVEvent(event_type="face_disappeared", severity="low", details={}))
            if (
                state.consecutive_no_face >= self.config.prolonged_absence_frames
                and self._can_emit(state, "face_absent_prolonged")
            ):
                events.append(
                    CVEvent(
                        event_type="face_absent_prolonged",
                        severity="high",
                        details={"consecutive_frames": state.consecutive_no_face},
                    )
                )
            state.last_face_present = False
        else:
            if state.last_face_present is False and self._can_emit(state, "face_reappeared"):
                events.append(CVEvent(event_type="face_reappeared", severity="low", details={}))
            state.consecutive_no_face = 0
            state.last_face_present = True

        # Multiple faces
        if face_count > 1 and self._can_emit(state, "multiple_faces"):
            events.append(
                CVEvent(
                    event_type="multiple_faces",
                    severity="high",
                    details={"faces_detected": face_count},
                )
            )

        # Head pose prolonged away (advisory unless sustained)
        if face_count == 1 and head_pose not in ("facing_screen", "unknown"):
            state.consecutive_away_head += 1
            if (
                state.consecutive_away_head >= self.config.prolonged_away_frames
                and self._can_emit(state, "head_pose_away_prolonged")
            ):
                events.append(
                    CVEvent(
                        event_type="head_pose_away_prolonged",
                        severity="low",
                        details={"head_pose": head_pose, "consecutive_frames": state.consecutive_away_head},
                    )
                )
        else:
            state.consecutive_away_head = 0

        # Eye gaze prolonged away (explicitly weak signal)
        if face_count == 1 and gaze_status == "away":
            state.consecutive_away_gaze += 1
            if (
                state.consecutive_away_gaze >= self.config.prolonged_away_frames + 1
                and self._can_emit(state, "gaze_away_prolonged")
            ):
                events.append(
                    CVEvent(
                        event_type="gaze_away_prolonged",
                        severity="low",
                        details={
                            "note": "Weak gaze signal only; requires contextual review.",
                            "consecutive_frames": state.consecutive_away_gaze,
                        },
                    )
                )
        else:
            state.consecutive_away_gaze = 0

        # Electronic devices detected in FOV
        if devices_detected and self._can_emit(state, "device_detected"):
            events.append(
                CVEvent(
                    event_type="device_detected",
                    severity="high",
                    details={"devices": devices_detected},
                )
            )

        return events
