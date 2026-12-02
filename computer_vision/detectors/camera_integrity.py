"""Camera stream integrity, obstruction, lighting, and frozen-frame checks."""

import base64
from dataclasses import dataclass
from typing import Optional, Tuple
import cv2
import numpy as np


@dataclass
class IntegrityReport:
    valid_frame: bool
    lighting_ok: bool
    obstruction_detected: bool
    frozen_detected: bool
    mean_brightness: float
    pixel_std: float
    reason: Optional[str] = None


MAX_FRAME_PIXELS = 2560 * 1920
MAX_FRAME_DIM = 2560


def decode_base64_frame(frame_base64: str) -> Optional[np.ndarray]:
    """Decode a base64 JPEG/PNG frame (with or without data URL prefix) into BGR ndarray with bomb guard."""
    if not frame_base64 or len(frame_base64) > 4_000_000:
        return None
    raw = frame_base64
    if "," in raw and raw.startswith("data:"):
        raw = raw.split(",", 1)[1]
    try:
        img_bytes = base64.b64decode(raw, validate=True)
        if len(img_bytes) > 3_000_000:
            return None
        arr = np.frombuffer(img_bytes, dtype=np.uint8)
        frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if frame is None or len(frame.shape) < 2:
            return None
        h, w = frame.shape[:2]
        if h <= 0 or w <= 0 or h > MAX_FRAME_DIM or w > MAX_FRAME_DIM or (h * w) > MAX_FRAME_PIXELS:
            return None
        return frame
    except Exception:
        return None


class CameraIntegrityDetector:
    """Detects dark/covered lenses, blurred obstruction, invalid streams, and frozen frames."""

    def __init__(
        self,
        dark_brightness_threshold: float = 18.0,
        obstruction_std_threshold: float = 8.0,
        frozen_diff_threshold: float = 0.8,
        blur_laplacian_threshold: float = 10.0,
    ) -> None:
        self.dark_brightness_threshold = dark_brightness_threshold
        self.obstruction_std_threshold = obstruction_std_threshold
        self.frozen_diff_threshold = frozen_diff_threshold
        self.blur_laplacian_threshold = blur_laplacian_threshold

    def inspect(
        self,
        frame: Optional[np.ndarray],
        prev_gray_thumb: Optional[np.ndarray] = None,
    ) -> Tuple[IntegrityReport, Optional[np.ndarray]]:
        if frame is None or frame.size == 0 or len(frame.shape) < 2:
            return (
                IntegrityReport(
                    valid_frame=False,
                    lighting_ok=False,
                    obstruction_detected=True,
                    frozen_detected=False,
                    mean_brightness=0.0,
                    pixel_std=0.0,
                    reason="empty_or_corrupt_frame",
                ),
                prev_gray_thumb,
            )

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        mean_val = float(np.mean(gray))
        std_val = float(np.std(gray))
        lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())

        thumb = cv2.resize(gray, (64, 48), interpolation=cv2.INTER_AREA)
        frozen = False
        if prev_gray_thumb is not None and prev_gray_thumb.shape == thumb.shape:
            diff = float(np.mean(cv2.absdiff(thumb, prev_gray_thumb)))
            if diff < self.frozen_diff_threshold and std_val > 2.0:
                frozen = True

        lighting_ok = mean_val >= self.dark_brightness_threshold
        blur_covered = lap_var < self.blur_laplacian_threshold and std_val < 24.0
        obstruction = (
            (mean_val < self.dark_brightness_threshold)
            or (std_val < self.obstruction_std_threshold)
            or blur_covered
        )
        reason = None
        if obstruction:
            reason = "camera_obstructed_or_covered" if blur_covered else "camera_obstructed_or_too_dark"
        elif frozen:
            reason = "frozen_video_feed"

        return (
            IntegrityReport(
                valid_frame=True,
                lighting_ok=lighting_ok,
                obstruction_detected=obstruction,
                frozen_detected=frozen,
                mean_brightness=round(mean_val, 2),
                pixel_std=round(std_val, 2),
                reason=reason,
            ),
            thumb,
        )
