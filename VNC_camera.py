import datetime
from pathlib import Path
import threading
import time

from statuses import setStatus


def apply_timestamp(frame, start=0):
    import cv2

    timestamp = str(round(time.time() - start, 5))
    cv2.putText(frame, timestamp, (0, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
    return frame


class VNC_camera:
    def __init__(self, index=0):
        import cv2

        self._cv2 = cv2
        self._recording_image = Path(__file__).with_name("1.jpg").read_bytes()
        self._stop = threading.Event()
        self._thread = None
        self._lock = threading.RLock()
        self.last_error = None
        self.video = cv2.VideoCapture(index)
        if not self.video.isOpened():
            self.video.release()
            self.last_error = "Cannot open camera"
            raise RuntimeError(self.last_error)
        setStatus("connectToPiCamera", "True")

    @property
    def is_recording(self):
        return self._thread is not None and self._thread.is_alive()

    def close(self):
        try:
            self.stop_recording()
        finally:
            self.video.release()
            setStatus("connectToPiCamera", "False")

    def get_frame(self):
        success, image = self.video.read()
        if not success:
            raise RuntimeError("Camera capture failed")
        success, jpeg = self._cv2.imencode(".jpg", image)
        if not success:
            raise RuntimeError("Camera JPEG encoding failed")
        return jpeg.tobytes()

    def start_recording(self, path):
        with self._lock:
            if self.is_recording:
                return
            self._stop.clear()
            self.last_error = None
            self._time_start = time.time()
            self._thread = threading.Thread(
                target=self.record_video, args=(path,), daemon=True
            )
            setStatus("writeFromPiCamera", "True")
            self._thread.start()

    def apply_timestamp(self, frame):
        return apply_timestamp(frame, self._time_start)

    def record_video(self, path):
        filename = path + datetime.datetime.now().strftime("%d-%m-%Y_%H-%M-%S") + ".avi"
        output = None
        try:
            output = self._cv2.VideoWriter(
                filename, self._cv2.VideoWriter_fourcc("X", "V", "I", "D"), 10,
                (int(self.video.get(3)), int(self.video.get(4)))
            )
            if not output.isOpened():
                raise RuntimeError("Cannot open video writer")
            while not self._stop.is_set():
                success, image = self.video.read()
                if not success:
                    raise RuntimeError("Camera capture failed")
                image = self._cv2.rotate(image, self._cv2.ROTATE_180)
                output.write(self.apply_timestamp(image))
        except Exception as exc:
            self.last_error = str(exc)
        finally:
            if output is not None:
                output.release()
            setStatus("writeFromPiCamera", "False")

    def stop_recording(self):
        with self._lock:
            self._stop.set()
            if self._thread is not None:
                self._thread.join(timeout=2)
                if self._thread.is_alive():
                    raise TimeoutError("Camera recording did not stop")
                self._thread = None

    def generate_frames(self):
        while True:
            if self.is_recording:
                frame = self._recording_image
                time.sleep(1)
            else:
                try:
                    frame = self.get_frame()
                except Exception as exc:
                    self.last_error = str(exc)
                    frame = self._recording_image
                    time.sleep(1)
            yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + frame + b"\r\n"


if __name__ == "__main__":
    import cv2

    capture = cv2.VideoCapture(0)
    output = cv2.VideoWriter(
        "outpy.avi", cv2.VideoWriter_fourcc("X", "V", "I", "D"), 15,
        (int(capture.get(3)), int(capture.get(4)))
    )
    try:
        while True:
            success, frame = capture.read()
            if not success:
                break
            frame = cv2.rotate(frame, cv2.ROTATE_180)
            cv2.imshow("frame", frame)
            output.write(apply_timestamp(frame))
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
    finally:
        output.release()
        capture.release()
        cv2.destroyAllWindows()
