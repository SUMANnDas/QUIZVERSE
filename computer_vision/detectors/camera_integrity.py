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


def decode_base64_frame(frame_base64: str) -> Optional[np.ndarray]:
    """Decode a base64 JPEG/PNG frame (with or without data URL prefix) into BGR ndarray."""
    if not frame_base64:
        return None
    raw = frame_base64
    if "," in raw and raw.startswith("data:"):
        raw = raw.split(",", 1)[1]
    try:
        img_bytes = base64.b64decode(raw, validate=True)
        arr = np.frombuffer(img_bytes, dtype=np.uint8)
        frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        return frame
    except Exception:
        return None


class CameraIntegrityDetector:
    """Detects dark/covered lenses, invalid streams, and frozen frames."""

    def __init__(
        self,
        dark_brightness_threshold: float = 18.0,
        obstruction_std_threshold: float = 8.0,
        frozen_diff_threshold: float = 0.8,
    ) -> None:
        self.dark_brightness_threshold = dark_brightness_threshold
        self.obstruction_std_threshold = obstruction_std_threshold
        self.frozen_diff_threshold = frozen_diff_threshold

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

        thumb = cv2.resize(gray, (64, 48), interpolation=cv2.INTER_AREA)
        frozen = False
        if prev_gray_thumb is not None and prev_gray_thumb.shape == thumb.shape:
            diff = float(np.mean(cv2.absdiff(gray_1 := thumb, prev_gray_thumb)))
            if diff < self.frozen_diff_threshold and std_val > 2.0:
                frozen = True

        lighting_ok = mean_val >= self.dark_brightness_threshold
        obstruction = (mean_val < self.dark_brightness_threshold) or (std_val < self.obstruction_std_threshold)
        reason = None
        if obstruction:
            reason = "camera_obstructed_or_too_dark"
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
