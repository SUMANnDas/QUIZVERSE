"""Optional YOLO electronic device detector with confidence thresholds and offline-safe fallback."""

import os
from pathlib import Path
import tempfile
from typing import List
import numpy as np

from computer_vision.models.schemas import DetectedDevice

# Prevent Ultralytics from failing when AppData/HOME is read-only inside restricted sandboxes
os.environ.setdefault("YOLO_CONFIG_DIR", tempfile.gettempdir())

# Standard COCO class IDs for electronic devices visible in camera FOV
TARGET_COCO_CLASSES = {
    63: "laptop",
    65: "remote",
    66: "keyboard",
    67: "cell_phone",
    72: "tv_or_monitor",
}


class ElectronicDeviceDetector:
    """Detects visible electronic devices (phones, tablets/monitors, extra laptops) within camera FOV."""

    def __init__(
        self,
        enabled: bool = False,
        model_path: str = "yolov8n.pt",
        confidence_threshold: float = 0.55,
    ) -> None:
        self.enabled = enabled
        self.model_path = model_path
        self.confidence_threshold = confidence_threshold
        self._model = None
        self._load_error: str | None = None

        if self.enabled:
            self._try_load_model()

    def _try_load_model(self) -> None:
        if not Path(self.model_path).exists():
            self._load_error = f"YOLO weights not found locally at {self.model_path}; device detection disabled cleanly."
            return
        try:
            from ultralytics import YOLO

            self._model = YOLO(self.model_path)
        except Exception as exc:
            self._load_error = str(exc)
            self._model = None

    @property
    def is_ready(self) -> bool:
        return self.enabled and self._model is not None

    def detect(self, bgr_frame: np.ndarray) -> List[DetectedDevice]:
        """Run YOLO inference if enabled and weights are available; apply confidence threshold."""
        if not self.is_ready:
            return []

        results = self._model.predict(bgr_frame, conf=self.confidence_threshold, verbose=False)
        detected: List[DetectedDevice] = []
        for res in results:
            if res.boxes is None:
                continue
            for box in res.boxes:
                cls_id = int(box.cls[0])
                conf = float(box.conf[0])
                if cls_id in TARGET_COCO_CLASSES and conf >= self.confidence_threshold:
                    xyxy = [int(v) for v in box.xyxy[0].tolist()]
                    detected.append(
                        DetectedDevice(
                            label=TARGET_COCO_CLASSES[cls_id],
                            confidence=round(conf, 3),
                            bbox=xyxy,
                        )
                    )
        return detected
