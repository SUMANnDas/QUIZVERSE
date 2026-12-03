"""Head pose estimation (solvePnP) and eye gaze orientation via MediaPipe FaceMesh."""

from dataclasses import dataclass
import threading
from typing import Literal, Optional
import cv2
import mediapipe as mp
import numpy as np


HeadPoseLabel = Literal["facing_screen", "looking_left", "looking_right", "looking_up", "looking_down", "unknown"]
GazeLabel = Literal["center", "away", "unknown"]

# Canonical 3D face reference coordinates (mm) for 6 facial landmarks
_MODEL_POINTS_3D = np.array(
    [
        (0.0, 0.0, 0.0),          # Nose tip (1)
        (0.0, -330.0, -65.0),     # Chin (152)
        (-225.0, 170.0, -135.0),  # Left eye outer corner (33)
        (225.0, 170.0, -135.0),   # Right eye outer corner (263)
        (-150.0, -150.0, -125.0), # Left mouth corner (61)
        (150.0, -150.0, -125.0),  # Right mouth corner (291)
    ],
    dtype=np.float64,
)
_LANDMARK_INDICES = (1, 152, 33, 263, 61, 291)


@dataclass
class HeadAndGazeOutput:
    head_pose: HeadPoseLabel
    yaw_deg: Optional[float]
    pitch_deg: Optional[float]
    gaze_status: GazeLabel
    landmark_faces: int


class HeadAndGazeEstimator:
    """Estimates 3D head orientation and coarse eye gaze ratio from facial landmarks."""

    def __init__(self, yaw_threshold_deg: float = 24.0, pitch_threshold_deg: float = 20.0) -> None:
        self.yaw_threshold_deg = yaw_threshold_deg
        self.pitch_threshold_deg = pitch_threshold_deg
        self._tls = threading.local()
        self._lock = threading.Lock()
        self._mp_unavailable = not hasattr(mp, "solutions")

    def _get_face_mesh(self):
        if self._mp_unavailable:
            return None
        fm = getattr(self._tls, "face_mesh", None)
        if fm is None:
            with self._lock:
                try:
                    fm = mp.solutions.face_mesh.FaceMesh(
                        static_image_mode=True,
                        max_num_faces=3,
                        refine_landmarks=True,
                        min_detection_confidence=0.5,
                    )
                except Exception:
                    self._mp_unavailable = True
                    return None
            self._tls.face_mesh = fm
        return fm

    def estimate(self, bgr_frame: np.ndarray) -> HeadAndGazeOutput:
        fm = self._get_face_mesh()
        if fm is None:
            return HeadAndGazeOutput(
                head_pose="unknown",
                yaw_deg=None,
                pitch_deg=None,
                gaze_status="unknown",
                landmark_faces=0,
            )
        h, w = bgr_frame.shape[:2]
        rgb = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
        try:
            res = fm.process(rgb)
        except Exception:
            self._mp_unavailable = True
            res = None

        if not res or not res.multi_face_landmarks:
            return HeadAndGazeOutput(
                head_pose="unknown",
                yaw_deg=None,
                pitch_deg=None,
                gaze_status="unknown",
                landmark_faces=0,
            )

        landmarks = res.multi_face_landmarks[0].landmark
        image_points = np.array(
            [(landmarks[idx].x * w, landmarks[idx].y * h) for idx in _LANDMARK_INDICES],
            dtype=np.float64,
        )

        focal_length = float(w)
        center = (w / 2.0, h / 2.0)
        camera_matrix = np.array(
            [[focal_length, 0, center[0]], [0, focal_length, center[1]], [0, 0, 1]],
            dtype=np.float64,
        )
        dist_coeffs = np.zeros((4, 1), dtype=np.float64)

        success, rot_vec, _ = cv2.solvePnP(
            _MODEL_POINTS_3D,
            image_points,
            camera_matrix,
            dist_coeffs,
            flags=cv2.SOLVEPNP_ITERATIVE,
        )

        head_pose: HeadPoseLabel = "unknown"
        yaw_deg: Optional[float] = None
        pitch_deg: Optional[float] = None

        if success:
            rmat, _ = cv2.Rodrigues(rot_vec)
            angles, *_ = cv2.RQDecomp3x3(rmat)
            pitch_deg = round(float(angles[0]), 2)
            yaw_deg = round(float(angles[1]), 2)

            if yaw_deg > self.yaw_threshold_deg:
                head_pose = "looking_right"
            elif yaw_deg < -self.yaw_threshold_deg:
                head_pose = "looking_left"
            elif pitch_deg > self.pitch_threshold_deg:
                head_pose = "looking_up"
            elif pitch_deg < -self.pitch_threshold_deg:
                head_pose = "looking_down"
            else:
                head_pose = "facing_screen"

        gaze_status: GazeLabel = "unknown"
        if len(landmarks) >= 474:
            # Left iris center (468) relative to outer (33) and inner (133) eye corners
            l_outer_x = landmarks[33].x
            l_inner_x = landmarks[133].x
            l_iris_x = landmarks[468].x
            l_span = abs(l_inner_x - l_outer_x)

            r_inner_x = landmarks[362].x
            r_outer_x = landmarks[263].x
            r_iris_x = landmarks[473].x
            r_span = abs(r_outer_x - r_inner_x)

            ratios = []
            if l_span > 1e-4:
                ratios.append((l_iris_x - min(l_outer_x, l_inner_x)) / l_span)
            if r_span > 1e-4:
                ratios.append((r_iris_x - min(r_inner_x, r_outer_x)) / r_span)

            if ratios:
                avg_ratio = sum(ratios) / len(ratios)
                gaze_status = "center" if 0.28 <= avg_ratio <= 0.72 else "away"

        return HeadAndGazeOutput(
            head_pose=head_pose,
            yaw_deg=yaw_deg,
            pitch_deg=pitch_deg,
            gaze_status=gaze_status,
            landmark_faces=len(res.multi_face_landmarks),
        )
