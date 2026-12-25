import argparse
import time

from robot.abstracts.IAICamera import IAICamera
from picamera2 import Picamera2, controls
import cv2

class RaspiCamera(IAICamera):

    def __init__(self,
                 modelPath: str,
                 objectNames = None,
                 focalLength: float = 0.0,
                 imageRes: tuple[int, int] = (512, 512),
                 outputDir: str = "saved_frames",
                 cameraIndex: int = 0,
                 showLiveFeed: bool = False,
                 saveFrames: bool = False,
                 lensPosition: float = 50.0,
                 scalerCrop: tuple[int, int, int, int] | None = None,
                 ):
        """
        lensPosition and scalerCrop are the values printed by robot/calibration/focus_tuner.py.

        :param lensPosition: Manual focus in dioptres (1 / meters): 0 is infinity, higher is closer.
        :param scalerCrop: Sensor area to use, as (x, y, width, height) in sensor pixels.
                           None uses the whole sensor.
        """

        super().__init__(modelPath=modelPath, imageRes=imageRes, focalLength=focalLength, objectNames=objectNames,
                         outputDir=outputDir, showLiveFeed=showLiveFeed, saveFrames=saveFrames)

        # camera configuration:
        self._picam = Picamera2(camera_num=cameraIndex)

        # Use the full-sensor mode so we get the entire FOV (smaller modes are often cropped).
        sensorW, sensorH = self._picam.sensor_resolution

        # Ask the ISP for a frame with the same aspect ratio as the area we read (the crop, or the
        # whole sensor), so the picture is not stretched or cut. Scale it down so its short side is
        # just big enough for the target resolution - the final square crop + resize happens in
        # captureFrame().
        sourceW, sourceH = scalerCrop[2:] if scalerCrop is not None else (sensorW, sensorH)
        targetDim = max(imageRes)
        scale = min(1.0, targetDim / min(sourceW, sourceH))
        mainSize = (round(sourceW * scale) // 2 * 2, round(sourceH * scale) // 2 * 2)

        config = self._picam.create_preview_configuration(
            main={"size": mainSize, "format": "RGB888"},
            raw={"size": (sensorW, sensorH)},
        )
        self._picam.align_configuration(config)
        self._picam.configure(config)

        self._picam.start()

        cameraControls = {
            "AfMode": 0,  # manual focus
            "LensPosition": lensPosition,
        }
        if scalerCrop is not None:
            cameraControls["ScalerCrop"] = tuple(scalerCrop)
        # Without a crop, make sure the ISP reads the whole sensor area (no digital zoom).
        elif "ScalerCrop" in self._picam.camera_controls:
            cameraControls["ScalerCrop"] = self._picam.camera_controls["ScalerCrop"][1]
        self._picam.set_controls(cameraControls)

        # calibration:
        if self._focalLength == 0.0:
            self.calibrate(50)

    def captureFrame(self) -> None:
        """Updates the object information by capturing an image,
        and making the model look for the objects in it.
        """

        # Picamera2's "RGB888" format is stored in memory as B,G,R per pixel,
        # which is already the channel order OpenCV expects - no conversion needed.
        # Cut the sides to a square, then scale the whole square down to imageRes.
        return self._cropAndScale(self._picam.capture_array())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the Raspberry Pi camera object detection.")
    parser.add_argument("--showLiveFeed", action="store_true",
                        help="Show a live window with the detected objects boxed.")
    parser.add_argument("--camera", type=int, default=0,
                        help="Camera index to use (default: 0).")
    parser.add_argument("--saveFrames", action="store_true",
                        help="Save every annotated frame to saved_frames/.")
    # These two must also exist in robot/__init__.py, which parses the same command line first.
    parser.add_argument("--lensPosition", type=float, default=50.0,
                        help="Manual focus from focus_tuner.py (default: 50).")
    parser.add_argument("--scalerCrop", type=int, nargs=4, default=None, metavar=("X", "Y", "W", "H"),
                        help="Crop area from focus_tuner.py (default: whole sensor).")
    args = parser.parse_args()

    cam = RaspiCamera("robot/models/best-V8.0.onnx",
                      cameraIndex=args.camera,
                      showLiveFeed=args.showLiveFeed,
                      saveFrames=args.saveFrames,
                      lensPosition=args.lensPosition,
                      scalerCrop=args.scalerCrop)

    try:
        while True:
            print(cam.getObjects(mirror=True))
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        cv2.destroyAllWindows()
