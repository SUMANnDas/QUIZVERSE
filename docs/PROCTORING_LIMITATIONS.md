# Proctoring Capabilities & Known Technical Limitations

## Computer Vision & Browser Proctoring Scope
QUIZVERSE applies layered integrity signals with explicit consent:
1. **Browser Activity Guard**: Logs tab switches (`visibilitychange`), window focus loss (`blur`), fullscreen exits, copy/paste/context-menu attempts, print triggers, and restricted shortcut keys.
2. **Ephemeral Webcam Analysis**: Uses OpenCV + MediaPipe (`FaceDetection`, `FaceMesh` 3D head pose via `solvePnP`, and iris gaze estimation) plus optional YOLO object detection (`cell_phone`, `laptop`, `tv_or_monitor` above confidence threshold).
3. **Configurable Risk Engine**: Aggregates browser and CV events with cooldown deduplication and time decay into `Normal (0–19)`, `Low (20–39)`, `Moderate (40–69)`, and `High (70–100)` risk tiers.

## Known Technical & Ethical Limitations
- **Not a Secure OS Kiosk**: Standard web browsers cannot block operating-system screen-capture utilities, virtual machines, secondary physical monitors/devices outside the webcam's field of view, or OS-level hotkeys.
- **Weak Behavioral Signals**: Head orientation and eye gaze deviations can occur naturally during thinking or reading wide screens. They carry low weights and never prove misconduct independently.
- **Device Detection Scope**: Optional YOLO detection can only flag recognizable devices physically visible within the webcam frame above the configured confidence threshold.
- **Human Review Requirement**: Proctoring risk scores surface evidence timelines for qualified administrators (`Approve`, `Flag`, or `Invalidate` with mandatory audit notes)—never automated guilt verdicts.
- **Privacy Guarantee**: Frames are processed ephemerally in memory by default (`PROCTORING_STORE_SNAPSHOTS=false`), avoiding continuous video upload or retention.
