"""Live tool for finding the camera's manual focus and crop.

Run it from the project root, on the Pi's desktop:
    python robot/calibration/focus_tuner.py

(Not with "python -m": that loads the whole robot package, which parses its own arguments.)

Keys (click the video window first):
    Up / Down       focus closer / farther       (or + / -)
    Right / Left    crop more / less             (or ] / [)
    W A S D         move the crop area
    F               switch between fine and coarse focus steps
    C               center the crop area
    P               print the current settings
    Q / Esc         print the settings and quit
"""
from __future__ import annotations

import argparse

import cv2
from picamera2 import Picamera2

WINDOW = "Focus tuner"
FOCUS_STEPS = (0.5, 2.0)  # fine, coarse (dioptres)
CROP_STEP = 50  # sensor pixels
MOVE_STEP = 20  # sensor pixels
MIN_CROP = 300  # sensor pixels

# Arrow key codes returned by cv2.waitKeyEx() on Linux, after masking with 0xFFFF.
LEFT, UP, RIGHT, DOWN = 0xFF51, 0xFF52, 0xFF53, 0xFF54


def clamp(value, low, high):
    return max(low, min(high, value))


class Tuner:
    """Holds the focus and the square crop area, and keeps both within the camera's limits."""

    def __init__(self, focusRange, sensorArea, focus: float, crop: int | None):
        self.focusMin, self.focusMax = focusRange
        self.areaX, self.areaY, self.areaW, self.areaH = sensorArea
        self.maxCrop = min(self.areaW, self.areaH)

        self.focus = clamp(focus, self.focusMin, self.focusMax)
        self.focusStep = FOCUS_STEPS[0]
        self.side = clamp(crop or self.maxCrop, MIN_CROP, self.maxCrop)
        self.center()

    def center(self) -> None:
        self.centerX = self.areaX + self.areaW // 2
        self.centerY = self.areaY + self.areaH // 2

    def move(self, dx: int, dy: int) -> None:
        self.centerX += dx
        self.centerY += dy
        self._keepInside()

    def resize(self, change: int) -> None:
        self.side = clamp(self.side + change, MIN_CROP, self.maxCrop)
        self._keepInside()

    def changeFocus(self, direction: int) -> None:
        self.focus = clamp(self.focus + direction * self.focusStep, self.focusMin, self.focusMax)

    def _keepInside(self) -> None:
        half = self.side // 2
        self.centerX = clamp(self.centerX, self.areaX + half, self.areaX + self.areaW - (self.side - half))
        self.centerY = clamp(self.centerY, self.areaY + half, self.areaY + self.areaH - (self.side - half))

    def cropArea(self) -> tuple[int, int, int, int]:
        half = self.side // 2
        return self.centerX - half, self.centerY - half, self.side, self.side

    def cameraControls(self) -> dict:
        return {"AfMode": 0, "LensPosition": float(self.focus), "ScalerCrop": self.cropArea()}

    def handleKey(self, key: int) -> bool:
        """Applies a key press. Returns True if a camera setting may have changed."""
        char = chr(key).lower() if 0 < key < 128 else ""

        if key == UP or char in ("+", "="):
            self.changeFocus(1)
        elif key == DOWN or char == "-":
            self.changeFocus(-1)
        elif key == RIGHT or char == "]":
            self.resize(-CROP_STEP)
        elif key == LEFT or char == "[":
            self.resize(CROP_STEP)
        elif char == "w":
            self.move(0, -MOVE_STEP)
        elif char == "s":
            self.move(0, MOVE_STEP)
        elif char == "a":
            self.move(-MOVE_STEP, 0)
        elif char == "d":
            self.move(MOVE_STEP, 0)
        elif char == "c":
            self.center()
        elif char == "f":
            self.focusStep = FOCUS_STEPS[1] if self.focusStep == FOCUS_STEPS[0] else FOCUS_STEPS[0]
            return False
        else:
            return False
        return True

    def printSettings(self) -> None:
        crop = self.cropArea()
        print("\nIn code:")
        print(f"    RaspiCamera(..., lensPosition={self.focus:.1f}, scalerCrop={crop})")
        print("From the command line:")
        print(f"    python -m robot.components.raspiCamera --showLiveFeed "
              f"--lensPosition {self.focus:.1f} --scalerCrop {' '.join(map(str, crop))}")


def drawOverlay(frame, tuner: Tuner, sharpness: float, lensPosition) -> None:
    h, w = frame.shape[:2]
    white, green, black = (255, 255, 255), (0, 255, 0), (0, 0, 0)

    # The crosshair and circle help to line the crop up with the edge of the ball.
    cv2.line(frame, (w // 2, 0), (w // 2, h), white, 1)
    cv2.line(frame, (0, h // 2), (w, h // 2), white, 1)
    cv2.circle(frame, (w // 2, h // 2), min(w, h) // 2 - 1, white, 1)

    reported = f"{lensPosition:.1f}" if lensPosition is not None else "?"
    lines = [
        f"Focus: {tuner.focus:.1f} (camera: {reported}, max: {tuner.focusMax:.1f}, step: {tuner.focusStep})",
        f"Crop: {tuner.side} of {tuner.maxCrop} px ({100 * tuner.side / tuner.maxCrop:.0f}%)",
        f"Sharpness: {sharpness:.0f}",
    ]
    for i, text in enumerate(lines):
        position = (10, 25 + i * 25)
        cv2.putText(frame, text, position, cv2.FONT_HERSHEY_SIMPLEX, 0.6, black, 4)
        cv2.putText(frame, text, position, cv2.FONT_HERSHEY_SIMPLEX, 0.6, green, 1)


def main() -> None:
    parser = argparse.ArgumentParser(description="Tune the camera's manual focus and crop live.")
    parser.add_argument("--camera", type=int, default=0, help="Camera index (default: 0).")
    parser.add_argument("--focus", type=float, default=20.0, help="Starting LensPosition (default: 20).")
    parser.add_argument("--crop", type=int, default=None,
                        help="Starting crop side in sensor pixels (default: largest square).")
    parser.add_argument("--size", type=int, default=800, help="Size of the live picture (default: 800).")
    args = parser.parse_args()

    cam = Picamera2(camera_num=args.camera)
    try:
        # Read the full sensor and output a square, so a square ScalerCrop is not stretched.
        cam.configure(cam.create_preview_configuration(
            main={"size": (args.size, args.size), "format": "RGB888"},
            raw={"size": cam.sensor_resolution},
        ))
        if "LensPosition" not in cam.camera_controls:
            raise SystemExit("This camera has no adjustable focus.")

        focusMin, focusMax, _ = cam.camera_controls["LensPosition"]
        tuner = Tuner((focusMin, focusMax), cam.camera_controls["ScalerCrop"][1], args.focus, args.crop)

        cam.start()
        cam.set_controls(tuner.cameraControls())
        cv2.namedWindow(WINDOW, cv2.WINDOW_AUTOSIZE)
        print(__doc__)

        while True:
            request = cam.capture_request()
            try:
                frame = request.make_array("main").copy()
                metadata = request.get_metadata()
            finally:
                request.release()

            sharpness = cv2.Laplacian(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var()
            drawOverlay(frame, tuner, sharpness, metadata.get("LensPosition"))
            cv2.imshow(WINDOW, frame)

            key = cv2.waitKeyEx(1)
            if key == -1:
                continue
            key &= 0xFFFF  # drop modifier flags such as Num Lock

            if key in (27, ord("q"), ord("Q")):
                break
            if key in (ord("p"), ord("P")):
                tuner.printSettings()
            elif tuner.handleKey(key):
                cam.set_controls(tuner.cameraControls())

        tuner.printSettings()
    except KeyboardInterrupt:
        pass
    finally:
        cam.close()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
