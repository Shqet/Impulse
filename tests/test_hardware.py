import importlib
import sys
import threading
import time
import unittest
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import PWM_generator
import zet230_nutrition
from pi_camera_class import Picamera, generate_frames
from statuses import getStatuses, setStatus
from uart1 import uart1


class HardwareTests(unittest.TestCase):
    def test_imports_do_not_require_hardware_packages(self):
        unavailable = {name: None for name in ("serial", "picamera2", "cv2", "gpiod", "uvc")}
        modules = (
            "uart1", "pi_camera_class", "pi_camera", "VNC_camera", "h264_camera",
            "GPIO_test", "PWM_generator", "zet230_nutrition",
        )
        with patch.dict(sys.modules, unavailable):
            for module in modules:
                importlib.import_module(module)

    @patch("recording_files.datetime")
    def test_uart_opens_only_when_recording_and_joins(self, clock):
        clock.now.return_value = datetime(2024, 1, 1)
        port = MagicMock()
        received = threading.Event()

        def read(size):
            received.set()
            time.sleep(0.01)
            return b"x"

        port.read.side_effect = read
        serial = SimpleNamespace(Serial=MagicMock(return_value=port), STOPBITS_ONE=1, EIGHTBITS=8)
        with TemporaryDirectory() as directory, patch.dict(sys.modules, {"serial": serial}):
            device = uart1()
            serial.Serial.assert_not_called()
            device.start_read(str(Path(directory) / "uart"))
            self.assertTrue(received.wait(1))
            device.start_read(str(Path(directory) / "uart"))
            device.stop_read()
            device.stop_read()
            serial.Serial.assert_called_once()
            port.close.assert_called_once()
            self.assertFalse(device.is_recording)
            self.assertEqual(getStatuses()["writeFromUART"], "False")
            files = list(Path(directory).glob("*.bin"))
            self.assertEqual(len(files), 1)
            self.assertTrue(files[0].read_bytes().startswith(b"x"))
            received.clear()
            device.start_read(str(Path(directory) / "uart"))
            self.assertTrue(received.wait(1))
            device.stop_read()
            self.assertEqual(len(list(Path(directory).glob("*.bin"))), 2)

    def test_unavailable_camera_has_fallback(self):
        with patch.dict(sys.modules, {"cv2": None}):
            camera = Picamera()
        self.assertFalse(camera.is_available)
        self.assertTrue(camera.last_error)
        self.assertFalse(camera.is_recording)
        self.assertEqual(next(camera.generate_frames()), next(generate_frames()))
        with self.assertRaises(RuntimeError):
            camera.pi_camera_start("missing")
        camera.close()

    @patch("recording_files.datetime")
    def test_two_camera_statuses_follow_actual_recordings(self, clock):
        clock.now.return_value = datetime(2024, 1, 1)
        devices = [MagicMock(), MagicMock()]
        picamera = SimpleNamespace(Picamera2=MagicMock(side_effect=devices), MappedArray=MagicMock())
        encoders = SimpleNamespace(H264Encoder=MagicMock())
        cv2 = SimpleNamespace(FONT_HERSHEY_SIMPLEX=0)
        with patch.dict(sys.modules, {
            "cv2": cv2, "picamera2": picamera, "picamera2.encoders": encoders,
        }):
            first, second = Picamera(0), Picamera(1)
        with TemporaryDirectory() as directory:
            prefix = str(Path(directory) / "first")
            try:
                first.pi_camera_start(prefix)
                first.pi_camera_start(prefix)
                second.pi_camera_start(str(Path(directory) / "second"))
                devices[0].start_recording.assert_called_once()
                first.pi_camera_stop()
                self.assertFalse(first.is_recording)
                self.assertTrue(second.is_recording)
                self.assertEqual(getStatuses()["writeFromPiCamera"], "True")
                first.pi_camera_start(prefix)
                files = list(Path(directory).glob("first*.h264"))
                self.assertEqual(len(files), 2)
                first.close()
                self.assertEqual(getStatuses()["connectToPiCamera"], "True")
            finally:
                first.close()
                second.close()
        self.assertEqual(getStatuses()["writeFromPiCamera"], "False")
        self.assertEqual(getStatuses()["connectToPiCamera"], "False")

    def test_partial_camera_start_is_stopped(self):
        device = MagicMock()
        device.start_recording.side_effect = RuntimeError("partial recording")
        picamera = SimpleNamespace(Picamera2=MagicMock(return_value=device), MappedArray=MagicMock())
        encoders = SimpleNamespace(H264Encoder=MagicMock())
        cv2 = SimpleNamespace(FONT_HERSHEY_SIMPLEX=0)
        with patch.dict(sys.modules, {
            "cv2": cv2, "picamera2": picamera, "picamera2.encoders": encoders,
        }):
            camera = Picamera()
        with TemporaryDirectory() as directory:
            with self.assertRaisesRegex(RuntimeError, "partial recording"):
                camera.pi_camera_start(str(Path(directory) / "camera"))
            device.stop_recording.assert_called_once()
            self.assertTrue(camera.is_available)
            self.assertFalse(camera.is_recording)
            self.assertEqual(camera.last_error, "partial recording")
            camera.close()

    def test_failed_partial_camera_cleanup_closes_device(self):
        device = MagicMock()
        device.start_recording.side_effect = RuntimeError("partial recording")
        device.stop_recording.side_effect = RuntimeError("cannot stop encoder")
        picamera = SimpleNamespace(Picamera2=MagicMock(return_value=device), MappedArray=MagicMock())
        encoders = SimpleNamespace(H264Encoder=MagicMock())
        cv2 = SimpleNamespace(FONT_HERSHEY_SIMPLEX=0)
        with patch.dict(sys.modules, {
            "cv2": cv2, "picamera2": picamera, "picamera2.encoders": encoders,
        }):
            camera = Picamera()
        with TemporaryDirectory() as directory:
            with self.assertRaisesRegex(RuntimeError, "partial recording"):
                camera.pi_camera_start(str(Path(directory) / "camera"))
            device.close.assert_called_once()
            self.assertFalse(camera.is_available)
            self.assertFalse(camera.is_recording)
            self.assertIn("partial recording", camera.last_error)
            self.assertIn("cannot stop encoder", camera.last_error)
            self.assertEqual(getStatuses()["writeFromPiCamera"], "False")

    def test_gpio_and_pwm_open_and_release_explicitly(self):
        chip = MagicMock()
        gpiod = SimpleNamespace(Chip=MagicMock(return_value=chip), LINE_REQ_DIR_OUT=1)
        with patch.dict(sys.modules, {"gpiod": gpiod}):
            gpiod.Chip.assert_not_called()
            zet230_nutrition.mode_on()
            zet230_nutrition.mode_off()
            zet230_nutrition.close_gpio()
            chip.get_line.return_value.release.assert_called_once()
            chip.close.assert_called_once()
            PWM_generator.start_pwm()
            PWM_generator.start_pwm()
            PWM_generator.stop_pwm()
            PWM_generator.stop_pwm()
            self.assertEqual(chip.close.call_count, 2)
            self.assertEqual(gpiod.Chip.call_count, 2)
            self.assertEqual(chip.get_line.return_value.set_value.call_args.args, (0,))

    def test_status_snapshot_is_independent(self):
        setStatus("connectToUART", "False")
        snapshot = getStatuses()
        snapshot["connectToUART"] = "True"
        self.assertEqual(getStatuses()["connectToUART"], "False")


if __name__ == "__main__":
    unittest.main()
