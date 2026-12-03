"""MediaPipe Face Detection with OpenCV Haar Cascade fallback."""

from dataclasses import dataclass
import threading
from typing import List, Tuple
import cv2
import mediapipe as mp
import numpy as np


@dataclass
class FaceDetectionOutput:
    face_count: int
    boxes: List[Tuple[int, int, int, int]]
    confidences: List[float]
    backend_used: str


class FaceDetector:
    """Detects zero, one, or multiple faces in RGB/BGR frames."""

    def __init__(self, min_confidence: float = 0.5) -> None:
        self.min_confidence = min_confidence
        self._tls = threading.local()
        self._lock = threading.Lock()
        self._mp_unavailable = not hasattr(mp, "solutions")
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        self._haar = cv2.CascadeClassifier(cascade_path)

    def _get_mp_detector(self):
        if self._mp_unavailable:
            return None
        det = getattr(self._tls, "mp_detector", None)
        if det is None:
            with self._lock:
                try:
                    det = mp.solutions.face_detection.FaceDetection(
                        model_selection=0,
                        min_detection_confidence=self.min_confidence,
                    )
                except Exception:
                    self._mp_unavailable = True
                    return None
            self._tls.mp_detector = det
        return det

    def detect(self, bgr_frame: np.ndarray) -> FaceDetectionOutput:
        h, w = bgr_frame.shape[:2]
        results = None
        mp_det = self._get_mp_detector()
        if mp_det is not None:
            try:
                rgb = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
                results = mp_det.process(rgb)
            except Exception:
                self._mp_unavailable = True
                results = None

        boxes: List[Tuple[int, int, int, int]] = []
        confidences: List[float] = []

        if results and results.detections:
            for det in results.detections:
                score = float(det.score[0]) if det.score else 0.0
                if score < self.min_confidence:
                    continue
                bbox = det.location_data.relative_bounding_box
                x1 = max(0, int(bbox.xmin * w))
                y1 = max(0, int(bbox.ymin * h))
                bw = max(1, int(bbox.width * w))
                bh = max(1, int(bbox.height * h))
                boxes.append((x1, y1, bw, bh))
                confidences.append(round(score, 3))
            if boxes:
                return FaceDetectionOutput(
                    face_count=len(boxes),
                    boxes=boxes,
                    confidences=confidences,
                    backend_used="mediapipe",
                )

        # Fallback to Haar cascade when MediaPipe finds nothing (helps low-res synthetic or angled frames)
        if not self._haar.empty():
            gray = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2GRAY)
            haar_faces = self._haar.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(40, 40))
            if len(haar_faces) > 0:
                for (x, y, bw, bh) in haar_faces:
                    boxes.append((int(x), int(y), int(bw), int(bh)))
                    confidences.append(0.65)
                return FaceDetectionOutput(
                    face_count=len(boxes),
                    boxes=boxes,
                    confidences=confidences,
                    backend_used="opencv_haar_fallback",
                )

        return FaceDetectionOutput(face_count=0, boxes=[], confidences=[], backend_used="mediapipe")
