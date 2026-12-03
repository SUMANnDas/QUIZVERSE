"""Automated unit & integration tests for QUIZVERSE Computer Vision Proctoring Service."""

import base64
from pathlib import Path
import sys
from types import SimpleNamespace
import cv2
import httpx
import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from computer_vision.detectors.device_detector import ElectronicDeviceDetector  # noqa: E402
from computer_vision.detectors.face_detector import FaceDetectionOutput  # noqa: E402
from computer_vision.detectors.head_gaze import HeadAndGazeOutput  # noqa: E402
from computer_vision.models.schemas import CVConfig  # noqa: E402
from computer_vision.proctoring.pipeline import ProctoringFramePipeline  # noqa: E402
from computer_vision.services.server import app  # noqa: E402


def _encode_bgr_to_base64(frame: np.ndarray) -> str:
    ok, buf = cv2.imencode(".jpg", frame)
    assert ok
    return "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode("ascii")


def _make_textured_frame(brightness: int = 135, seed: int = 1) -> np.ndarray:
    rng = np.random.default_rng(seed)
    base = np.full((240, 320, 3), brightness, dtype=np.uint8)
    noise = rng.integers(-25, 25, size=(240, 320, 3), dtype=np.int16)
    return np.clip(base.astype(np.int16) + noise, 0, 255).astype(np.uint8)


def test_camera_interruption_none_and_dark_obstructed() -> None:
    pipeline = ProctoringFramePipeline(CVConfig(prolonged_absence_frames=2))
    res_none = pipeline.analyze_bgr_frame("sess_cam_1", None, track_temporal=True)
    assert res_none.camera_ok is False
    assert res_none.face_status == "camera_error"
    assert any(e.event_type == "camera_interruption" for e in res_none.events)

    dark_frame = np.zeros((240, 320, 3), dtype=np.uint8)
    res_dark = pipeline.analyze_bgr_frame("sess_cam_2", dark_frame, track_temporal=True)
    assert res_dark.camera_ok is False
    assert res_dark.obstruction_detected is True
    assert any(e.event_type == "camera_interruption" for e in res_dark.events)


def test_frozen_frame_detection() -> None:
    pipeline = ProctoringFramePipeline(CVConfig(frozen_diff_threshold=0.8))
    frame = _make_textured_frame(seed=42)
    r1 = pipeline.analyze_bgr_frame("sess_frozen", frame, track_temporal=True)
    assert r1.frozen_frame_detected is False
    r2 = pipeline.analyze_bgr_frame("sess_frozen", frame.copy(), track_temporal=True)
    assert r2.frozen_frame_detected is True
    assert any(e.event_type == "camera_interruption" for e in r2.events)


def test_no_face_and_prolonged_absence_transition(monkeypatch) -> None:
    pipeline = ProctoringFramePipeline(CVConfig(prolonged_absence_frames=2))
    monkeypatch.setattr(
        pipeline.face_detector,
        "detect",
        lambda _: FaceDetectionOutput(face_count=0, boxes=[], confidences=[], backend_used="mock"),
    )

    f1 = _make_textured_frame(seed=10)
    r1 = pipeline.analyze_bgr_frame("sess_noface", f1, track_temporal=True)
    assert r1.faces_detected == 0
    assert r1.face_status == "no_face"
    assert not any(e.event_type == "face_absent_prolonged" for e in r1.events)

    f2 = _make_textured_frame(seed=11)
    r2 = pipeline.analyze_bgr_frame("sess_noface", f2, track_temporal=True)
    assert r2.faces_detected == 0
    assert any(e.event_type == "face_absent_prolonged" for e in r2.events)


def test_single_face_and_multiple_faces_detection(monkeypatch) -> None:
    pipeline = ProctoringFramePipeline()
    monkeypatch.setattr(
        pipeline.face_detector,
        "detect",
        lambda _: FaceDetectionOutput(face_count=1, boxes=[(40, 40, 100, 100)], confidences=[0.95], backend_used="mediapipe"),
    )
    monkeypatch.setattr(
        pipeline.head_gaze,
        "estimate",
        lambda _: HeadAndGazeOutput(head_pose="facing_screen", yaw_deg=2.1, pitch_deg=-1.5, gaze_status="center", landmark_faces=1),
    )

    r_single = pipeline.analyze_bgr_frame("sess_faces", _make_textured_frame(seed=21), track_temporal=True)
    assert r_single.faces_detected == 1
    assert r_single.face_status == "one_face"
    assert r_single.head_pose == "facing_screen"

    # Now simulate second person entering frame
    monkeypatch.setattr(
        pipeline.face_detector,
        "detect",
        lambda _: FaceDetectionOutput(
            face_count=2,
            boxes=[(30, 40, 90, 90), (160, 40, 90, 90)],
            confidences=[0.94, 0.89],
            backend_used="mediapipe",
        ),
    )
    r_multi = pipeline.analyze_bgr_frame("sess_faces", _make_textured_frame(seed=22), track_temporal=True)
    assert r_multi.faces_detected == 2
    assert r_multi.face_status == "multiple_faces"
    assert any(e.event_type == "multiple_faces" for e in r_multi.events)


def test_device_detector_confidence_threshold_filtering() -> None:
    detector = ElectronicDeviceDetector(enabled=False, confidence_threshold=0.60)
    # Inject synthetic YOLO prediction boxes above & below threshold
    fake_boxes = [
        SimpleNamespace(cls=[67], conf=[0.42], xyxy=[np.array([10, 10, 50, 80])]),   # below 0.60 -> ignored
        SimpleNamespace(cls=[67], conf=[0.84], xyxy=[np.array([100, 50, 180, 190])]), # cell_phone -> kept
        SimpleNamespace(cls=[0], conf=[0.95], xyxy=[np.array([0, 0, 100, 100])]),     # person (not device) -> ignored
    ]
    detector.enabled = True
    detector._model = SimpleNamespace(predict=lambda *args, **kwargs: [SimpleNamespace(boxes=fake_boxes)])

    devices = detector.detect(_make_textured_frame(seed=33))
    assert len(devices) == 1
    assert devices[0].label == "cell_phone"
    assert devices[0].confidence == 0.84


@pytest.mark.asyncio
async def test_cv_microservice_endpoints_and_consent_guard() -> None:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://cvtest") as client:
        health = await client.get("/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"

        b64 = _encode_bgr_to_base64(_make_textured_frame(seed=99))
        denied = await client.post("/analyze-frame", json={"session_id": "s1", "frame_base64": b64, "consent_granted": False})
        assert denied.status_code == 403

        allowed = await client.post("/analyze-frame", json={"session_id": "s1", "frame_base64": b64, "consent_granted": True})
        assert allowed.status_code == 200
        assert allowed.json()["camera_ok"] is True


@pytest.mark.asyncio
async def test_covered_blurred_finger_camera_and_service_key_guard(monkeypatch) -> None:
    pipeline = ProctoringFramePipeline()
    # Smooth blurred warm frame simulating a finger pressed over the lens (not pitch black, near-zero edges)
    finger_frame = np.full((240, 320, 3), (42, 48, 95), dtype=np.uint8)
    finger_frame[:, :160] += 4
    result = pipeline.analyze_bgr_frame("sess_finger", finger_frame, track_temporal=False)
    assert result.camera_ok is False
    assert result.obstruction_detected is True
    assert result.face_status == "camera_error"
    assert result.camera_verified_person is False

    # Oversized decompression-bomb dimensions are rejected safely by decode_base64_frame guard
    monkeypatch.setattr("computer_vision.detectors.camera_integrity.MAX_FRAME_DIM", 128)
    oversized = _make_textured_frame(seed=55)
    oversized_res = pipeline.analyze_base64_frame("sess_big", _encode_bgr_to_base64(oversized), track_temporal=False)
    assert oversized_res.camera_ok is False
    assert oversized_res.face_status == "camera_error"

    # When CV_SERVICE_API_KEY is configured, /analyze-frame must enforce X-CV-Key fail-closed
    monkeypatch.setenv("CV_SERVICE_API_KEY", "test-cv-secret-123")
    transport = httpx.ASGITransport(app=app)
    b64 = _encode_bgr_to_base64(_make_textured_frame(seed=77))
    async with httpx.AsyncClient(transport=transport, base_url="http://cvtest") as client:
        unauth = await client.post("/analyze-frame", json={"session_id": "s2", "frame_base64": b64, "consent_granted": True})
        assert unauth.status_code == 401
        auth = await client.post(
            "/analyze-frame",
            headers={"X-CV-Key": "test-cv-secret-123"},
            json={"session_id": "s2", "frame_base64": b64, "consent_granted": True},
        )
        assert auth.status_code == 200


def test_mediapipe_missing_solutions_graceful_haar_fallback(monkeypatch) -> None:
    import computer_vision.detectors.face_detector as fd_mod
    import computer_vision.detectors.head_gaze as hg_mod

    monkeypatch.delattr(fd_mod.mp, "solutions", raising=False)
    monkeypatch.delattr(hg_mod.mp, "solutions", raising=False)

    pipeline = ProctoringFramePipeline()
    frame = _make_textured_frame(seed=88)
    result = pipeline.analyze_bgr_frame("sess_no_mp_sol", frame, track_temporal=False)
    assert result.camera_ok is True
    assert result.head_pose == "unknown"
    assert result.faces_detected >= 0
