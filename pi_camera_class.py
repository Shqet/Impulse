import datetime
from pathlib import Path
import threading
import time
import weakref

from statuses import setStatus


def _multipart(frame):
    return b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + frame + b"\r\n"


def generate_frames():
    yield _multipart(Path(__file__).with_name("1.jpg").read_bytes())


class Picamera:
    _instances = weakref.WeakSet()
    _status_lock = threading.Lock()

    def __init__(self, camera_number=0, width=800, height=600, frame_rate=60.0):
        self.camera = None
        self._available = False
        self.last_error = None
        self.is_recording = False
        self._lock = threading.RLock()
        self._preview_interval = 1 / frame_rate
        self._cached_frame = None
        self._next_capture = 0
        self.time_start = time.time()
        self.colour = (0, 255, 0)
        self.origin = (0, 30)
        self.scale = 1
        self.thickness = 2

        try:
            import cv2
            from picamera2 import Picamera2, MappedArray
            from picamera2.encoders import H264Encoder

            self._cv2 = cv2
            self._mapped_array = MappedArray
            self._encoder = H264Encoder
            self.font = cv2.FONT_HERSHEY_SIMPLEX
            self.camera = Picamera2(camera_number)
            configuration = self.camera.create_preview_configuration(
                main={"format": "XRGB8888", "size": (width, height)}
            )
            self.camera.configure(configuration)
            self.camera.set_controls({"FrameRate": frame_rate})
            self.camera.pre_callback = self.apply_timestamp
            self.camera.start()
            self._available = True
        except Exception as exc:
            self.last_error = str(exc)
            if self.camera is not None:
                try:
                    self.camera.close()
                except Exception as cleanup_error:
                    self.last_error += f"; {cleanup_error}"
                self.camera = None
        with self._status_lock:
            self._instances.add(self)
            self._update_statuses()

    @property
    def is_available(self):
        return self._available

    @classmethod
    def _update_statuses(cls):
        setStatus("connectToPiCamera", str(any(item.is_available for item in cls._instances)))
        setStatus("writeFromPiCamera", str(any(item.is_recording for item in cls._instances)))

    def apply_timestamp(self, request):
        timestamp = str(round(time.time() - self.time_start, 3))
        with self._mapped_array(request, "main") as mapped:
            self._cv2.putText(
                mapped.array, timestamp, self.origin, self.font, self.scale,
                self.colour, self.thickness
            )

    def get_camera_frame(self):
        with self._lock:
            if not self.is_available:
                return Path(__file__).with_name("1.jpg").read_bytes()
            if self._cached_frame is not None and time.monotonic() < self._next_capture:
                return self._cached_frame
            frame = self.camera.capture_array()
            success, buffer = self._cv2.imencode(".jpg", frame)
            if not success:
                raise RuntimeError("Camera JPEG encoding failed")
            self._cached_frame = buffer.tobytes()
            self._next_capture = time.monotonic() + self._preview_interval
            return self._cached_frame

    def generate_frames(self):
        while self.is_available:
            try:
                yield _multipart(self.get_camera_frame())
            except Exception as exc:
                self.last_error = str(exc)
                break
            time.sleep(self._preview_interval)
        yield from generate_frames()

    def pi_camera_start(self, path):
        with self._lock:
            if self.is_recording:
                return
            if not self.is_available:
                raise RuntimeError(self.last_error or "Camera unavailable")
            self.last_error = None
            recording_attempted = False
            try:
                encoder = self._encoder(bitrate=10000000)
                self.time_start = time.time()
                timestamp = datetime.datetime.now().strftime("%d-%m-%Y_%H-%M-%S_%f")
                filename = Path(f"{path}{timestamp}.h264")
                filename.touch(exist_ok=False)
                recording_attempted = True
                self.camera.start_recording(encoder, str(filename))
                with self._status_lock:
                    self.is_recording = True
                    self._update_statuses()
            except Exception as exc:
                self.last_error = str(exc)
                if recording_attempted:
                    self._recover_failed_start()
                raise

    def _recover_failed_start(self):
        # The driver may have started its encoder before raising. Stop it first.
        original_error = self.last_error
        with self._status_lock:
            self.is_recording = True
            self._update_statuses()
        try:
            self.pi_camera_stop()
        except Exception as exc:
            try:
                self._close_camera()
            except Exception as cleanup_error:
                self.last_error = f"{original_error}; cleanup: {exc}; {cleanup_error}"
                return
            self.last_error = f"{original_error}; cleanup: {exc}"

    def pi_camera_stop(self):
        with self._lock:
            if not self.is_recording:
                return
            try:
                self.camera.stop_recording()
                with self._status_lock:
                    self.is_recording = False
                    self._update_statuses()
                if self.is_available:
                    self.camera.start()
            except Exception as exc:
                self.last_error = str(exc)
                raise

    def close(self):
        with self._lock:
            if self.camera is None:
                return
            try:
                self.pi_camera_stop()
            finally:
                self._close_camera()

    def _close_camera(self):
        try:
            self.camera.close()
        except Exception as exc:
            self.last_error = str(exc)
            with self._status_lock:
                self._available = False
                self._update_statuses()
            raise
        else:
            with self._status_lock:
                self.camera = None
                self._available = False
                self.is_recording = False
                self._update_statuses()
