"""Ephemeral OpenCV + MediaPipe + optional YOLO frame proctoring analyzer."""

import time
from typing import Optional
import numpy as np

from computer_vision.detectors.camera_integrity import CameraIntegrityDetector, decode_base64_frame
from computer_vision.detectors.device_detector import ElectronicDeviceDetector
from computer_vision.detectors.face_detector import FaceDetector
from computer_vision.detectors.head_gaze import HeadAndGazeEstimator
from computer_vision.models.schemas import CVConfig, FrameAnalysisResult
from computer_vision.tracking.temporal_tracker import TemporalProctorTracker


class ProctoringFramePipeline:
    """Orchestrates ephemeral frame analysis without storing raw camera video."""

    def __init__(self, config: Optional[CVConfig] = None) -> None:
        self.config = config or CVConfig()
        self.integrity = CameraIntegrityDetector(
            dark_brightness_threshold=self.config.dark_brightness_threshold,
            obstruction_std_threshold=self.config.obstruction_std_threshold,
            frozen_diff_threshold=self.config.frozen_diff_threshold,
        )
        self.face_detector = FaceDetector(min_confidence=self.config.min_face_confidence)
        self.head_gaze = HeadAndGazeEstimator(
            yaw_threshold_deg=self.config.yaw_threshold_deg,
            pitch_threshold_deg=self.config.pitch_threshold_deg,
        )
        self.device_detector = ElectronicDeviceDetector(
            enabled=self.config.yolo_enabled,
            model_path=self.config.yolo_model_path,
            confidence_threshold=self.config.yolo_confidence_threshold,
        )
        self.tracker = TemporalProctorTracker(config=self.config)

    def analyze_bgr_frame(self, session_id: str, frame: Optional[np.ndarray], track_temporal: bool = True) -> FrameAnalysisResult:
        t0 = time.perf_counter()
        state = self.tracker.get_state(session_id) if track_temporal else None
        prev_thumb = state.prev_gray_thumb if state else None

        report, new_thumb = self.integrity.inspect(frame, prev_gray_thumb=prev_thumb)
        if state is not None and new_thumb is not None:
            state.prev_gray_thumb = new_thumb

        if not report.valid_frame:
            events = (
                self.tracker.evaluate_transitions(
                    session_id=session_id,
                    camera_ok=False,
                    obstruction_detected=True,
                    frozen_detected=False,
                    face_count=0,
                    head_pose="unknown",
                    gaze_status="unknown",
                    devices_detected=[],
                )
                if track_temporal
                else []
            )
            return FrameAnalysisResult(
                camera_ok=False,
                obstruction_detected=True,
                lighting_ok=False,
                faces_detected=0,
                face_status="camera_error",
                events=events,
                processing_ms=round((time.perf_counter() - t0) * 1000, 2),
            )

        assert frame is not None
        face_out = self.face_detector.detect(frame)
        head_out = self.head_gaze.estimate(frame) if face_out.face_count >= 1 else None
        devices = self.device_detector.detect(frame)

        face_count = max(face_out.face_count, head_out.landmark_faces if head_out else 0)
        if face_count == 0:
            face_status = "no_face"
        elif face_count == 1:
            face_status = "one_face"
        else:
            face_status = "multiple_faces"

        head_pose = head_out.head_pose if head_out else "unknown"
        gaze_status = head_out.gaze_status if head_out else "unknown"
        camera_ok = report.valid_frame and not report.obstruction_detected and not report.frozen_detected
        if not camera_ok:
            face_status = "camera_error"
            face_count = 0

        events = (
            self.tracker.evaluate_transitions(
                session_id=session_id,
                camera_ok=camera_ok,
                obstruction_detected=report.obstruction_detected,
                frozen_detected=report.frozen_detected,
                face_count=face_count,
                head_pose=head_pose,
                gaze_status=gaze_status,
                devices_detected=[d.model_dump() for d in devices],
            )
            if track_temporal
            else []
        )

        return FrameAnalysisResult(
            camera_ok=camera_ok,
            camera_verified_person=bool(camera_ok and face_count == 1),
            obstruction_detected=report.obstruction_detected,
            frozen_frame_detected=report.frozen_detected,
            lighting_ok=report.lighting_ok,
            faces_detected=face_count,
            face_status=face_status,
            head_pose=head_pose,
            yaw_deg=head_out.yaw_deg if head_out else None,
            pitch_deg=head_out.pitch_deg if head_out else None,
            gaze_status=gaze_status,
            devices_detected=devices,
            events=events,
            processing_ms=round((time.perf_counter() - t0) * 1000, 2),
        )

    def analyze_base64_frame(self, session_id: str, frame_base64: str, track_temporal: bool = True) -> FrameAnalysisResult:
        frame = decode_base64_frame(frame_base64)
        return self.analyze_bgr_frame(session_id=session_id, frame=frame, track_temporal=track_temporal)
