import threading
import time

import pytest

from recording_controller import ControllerBusy, RecordingController


class Device:
    def __init__(self):
        self.connected = False
        self.is_recording = False
        self.last_error = None
        self.is_available = True
        self.stops = 0
        self.starts = 0
        self.fail_start = False
        self.finish_stop = None
        self.prefixes = []

    @property
    def is_connected(self):
        return self.connected

    def connect(self, cancel_event=None):
        self.connected = True

    def start(self, prefix):
        self.starts += 1
        self.prefixes.append(prefix)
        if self.fail_start:
            raise RuntimeError("start failed")
        self.is_recording = True

    startReadADC = start
    start_read = start
    pi_camera_start = start

    def stop(self):
        self.stops += 1
        if self.finish_stop:
            self.finish_stop.wait()
        self.is_recording = False

    stopReadADC = stop
    stop_read = stop
    pi_camera_stop = stop

    def disconnect(self):
        self.connected = False

    close = disconnect

    def generate_frames(self):
        yield b"camera"


def wait_for(controller, state, timeout=2):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        snapshot = controller.snapshot()
        if snapshot["state"] == state:
            return snapshot
        time.sleep(.005)
    pytest.fail(f"expected {state}: {controller.snapshot()}")


@pytest.fixture
def devices(tmp_path):
    zet, uart, camera = Device(), Device(), Device()
    ctl = RecordingController(tmp_path, zet, uart, {"imp_cam": camera, "fly_cam": None},
                              monitor_interval=.01, stop_timeout=.1)
    yield ctl, zet, uart, camera
    for device in (zet, uart, camera):
        if device.finish_stop:
            device.finish_stop.set()
    ctl.stop()
    try:
        ctl.close()
    except RuntimeError:
        pass


def test_one_session_and_guards(devices):
    ctl, zet, uart, camera = devices
    assert ctl.start()["state"] == "STARTING"
    with pytest.raises(ControllerBusy):
        ctl.start()
    snapshot = wait_for(ctl, "RECORDING")
    assert snapshot["connectToZet230"] == snapshot["writeFromZet230"] == "True"
    with pytest.raises(ControllerBusy):
        ctl.set_mode(True)
    with pytest.raises(ControllerBusy):
        ctl.schedule_reboot(lambda: None)
    with pytest.raises(ControllerBusy):
        with ctl.inactive():
            pass
    assert ctl.stop()["state"] == "STOPPING"
    wait_for(ctl, "IDLE")
    assert [d.stops for d in (zet, uart, camera)] == [1, 1, 1]
    assert not zet.connected


def test_partial_start_rollback(devices):
    ctl, zet, uart, camera = devices
    uart.fail_start = True
    ctl.start()
    result = wait_for(ctl, "ERROR")
    assert result["can_start"]
    assert "start failed" in result["error"]
    assert not zet.is_recording
    assert not zet.connected
    assert uart.stops == 1
    assert camera.starts == 0


def test_cancel_while_connecting(devices):
    ctl, zet, uart, camera = devices
    entered = threading.Event()

    def connect(cancel_event):
        entered.set()
        assert cancel_event.wait(1)
        raise InterruptedError()

    zet.connect = connect
    ctl.start()
    assert entered.wait(1)
    ctl.stop()
    wait_for(ctl, "IDLE")
    assert zet.starts == 0
    assert uart.starts == 0


def test_stop_is_bounded_and_independent(devices):
    ctl, zet, uart, camera = devices
    zet.finish_stop = threading.Event()
    ctl.start()
    wait_for(ctl, "RECORDING")
    ctl.stop()
    result = wait_for(ctl, "ERROR")
    assert not result["can_start"]
    assert not uart.is_recording
    assert not camera.is_recording
    assert "ZET230" in result["error"]
    zet.finish_stop.set()
    deadline = time.monotonic() + 1
    while not ctl.snapshot()["can_stop"]:
        assert time.monotonic() < deadline
        time.sleep(.005)
    ctl.stop()
    wait_for(ctl, "IDLE")


def test_device_failure_stops_others(devices):
    ctl, zet, uart, camera = devices
    ctl.start()
    wait_for(ctl, "RECORDING")
    uart.last_error = "port failure"
    uart.is_recording = False
    result = wait_for(ctl, "ERROR")
    assert "port failure" in result["error"]
    assert not camera.is_recording
    assert not zet.is_recording


def test_recording_error_during_stop_is_reported(devices):
    ctl, zet, uart, camera = devices
    original_stop = uart.stop_read

    def failed_flush():
        original_stop()
        uart.last_error = "disk full during flush"

    uart.stop_read = failed_flush
    ctl.start()
    wait_for(ctl, "RECORDING")
    ctl.stop()
    result = wait_for(ctl, "ERROR")
    assert "disk full during flush" in result["error"]
    assert result["can_start"]
    assert not zet.is_recording and not uart.is_recording and not camera.is_recording


def test_failed_worker_launch_can_be_retried(devices, monkeypatch):
    ctl, zet, uart, camera = devices
    start_thread = threading.Thread.start

    def fail_session(thread):
        if thread.name == "recording-session":
            raise RuntimeError("cannot start thread")
        return start_thread(thread)

    with monkeypatch.context() as patch:
        patch.setattr(threading.Thread, "start", fail_session)
        with pytest.raises(RuntimeError, match="cannot start thread"):
            ctl.start()
        assert ctl.snapshot()["state"] == "ERROR"
        assert ctl.snapshot()["can_start"]

    ctl.start()
    wait_for(ctl, "RECORDING")

    def fail_zet_stop(thread):
        if thread.name == "stop-ZET230":
            raise RuntimeError("cannot start stop thread")
        return start_thread(thread)

    with monkeypatch.context() as patch:
        patch.setattr(threading.Thread, "start", fail_zet_stop)
        ctl.stop()
        result = wait_for(ctl, "ERROR")
        assert not result["can_start"] and result["can_stop"]
        assert zet.is_recording and not uart.is_recording and not camera.is_recording

    ctl.stop()
    wait_for(ctl, "IDLE")
    assert not zet.is_recording


def test_reboot_failure_releases_guard(devices):
    ctl, _, _, _ = devices

    def fail():
        raise RuntimeError("reboot failed")

    ctl.schedule_reboot(fail)
    snapshot = wait_for(ctl, "ERROR")
    assert snapshot["can_start"]
    assert "reboot failed" in snapshot["error"]


def test_timed_stop_cannot_stop_subsequent_session(devices):
    ctl, zet, uart, camera = devices
    ctl.start(duration=.2)
    first = wait_for(ctl, "RECORDING")["session_id"]
    ctl.stop()
    wait_for(ctl, "IDLE")
    ctl.start()
    assert first != wait_for(ctl, "RECORDING")["session_id"]
    time.sleep(.3)
    assert ctl.snapshot()["state"] == "RECORDING"
    ctl.stop()
    wait_for(ctl, "IDLE")
    ctl.start(duration=.03)
    wait_for(ctl, "IDLE")
    assert len(set(zet.prefixes)) == 3
