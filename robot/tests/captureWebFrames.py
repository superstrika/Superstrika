import time
import os
import cv2
import numpy as np

# White balance (fixes a pink / off-colour image)
# The camera's own white balance temperature in Kelvin (roughly 2800-6500).
# Lower = bluer, higher = warmer. None = leave the camera on auto white balance.
WB_TEMPERATURE = None
# Software colour correction applied to every frame, as (blue, green, red) multipliers.
# For a pink image raise green a little, e.g. (1.0, 1.15, 1.0). None = no correction.
SOFTWARE_GAINS = None

# Directory where captured frames will be saved
output_dir = "saved_frames_raw"
os.makedirs(output_dir, exist_ok=True)


def main() -> None:

    # Initialize webcam (0 is usually the default built-in/USB camera)
    cap = cv2.VideoCapture(0)

    if not cap.isOpened():
        print("Error: Could not open camera.")
        return

    # White balance on the camera itself (not every USB camera supports this)
    if WB_TEMPERATURE:
        ok = cap.set(cv2.CAP_PROP_AUTO_WB, 0) and cap.set(cv2.CAP_PROP_WB_TEMPERATURE, WB_TEMPERATURE)
        if not ok:
            print("Warning: camera did not accept a manual white balance temperature.")
    else:
        cap.set(cv2.CAP_PROP_AUTO_WB, 1)

    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    print(f"Camera started. Resolution: {width}x{height}")
    print(f"Captured frames will be saved to '{output_dir}/' directory.")
    print("Press 'Enter' to capture and save the current frame.")
    print("Press 'q' to quit.")

    frame_count = 0

    try:
        while True:
            # Capture the current frame
            ret, frame = cap.read()
            if not ret:
                print("Failed to grab frame.")
                break

            # Software colour correction
            if SOFTWARE_GAINS:
                frame = np.clip(frame * np.array(SOFTWARE_GAINS), 0, 255).astype(np.uint8)

            # Display the live feed
            cv2.imshow("Webcam - Press Enter to Capture", frame)

            # Check for key press (non-blocking with 1ms delay)
            key = cv2.waitKey(1) & 0xFF

            if key == ord('q'):
                # Quit
                break
            elif key in (13, 10):  # Enter key (carriage return / line feed)
                # Capture and save frame
                frame_count += 1
                timestamp = time.strftime("%Y%m%d_%H%M%S_%f")
                filename = os.path.join(output_dir, f"raw_frame_{timestamp}.jpg")

                cv2.imwrite(filename, frame)
                print(f"[{frame_count}] Saved: {filename}")

    except KeyboardInterrupt:
        print("\nCapture stopped by user (Ctrl+C).")

    finally:
        cap.release()
        cv2.destroyAllWindows()
        print(f"\nSession complete. Total frames captured: {frame_count}")
        print(f"Frames saved in: {os.path.abspath(output_dir)}/")


if __name__ == "__main__":
    main()
