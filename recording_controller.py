"""Coordinates device recording lifecycles across all connected operators."""
import threading
import time
import uuid
from contextlib import contextmanager
from enum import Enum
from pathlib import Path


class RecordingState(str, Enum):
    IDLE = "IDLE"
    STARTING = "STARTING"
    RECORDING = "RECORDING"
    STOPPING = "STOPPING"
    ERROR = "ERROR"


class ControllerBusy(RuntimeError):
    pass


class RecordingController:
    def __init__(self, results_dir, zet, uart, cameras, *, mode_on=lambda: None,
                 mode_off=lambda: None, status_provider=lambda: {},
                 fallback_frames=lambda: iter(()), stop_timeout=40.0,
                 monitor_interval=0.2):
        self.results_dir = Path(results_dir)
        self.zet = zet
        self.uart = uart
        self.cameras = dict(cameras)
        self._mode_on = mode_on
        self._mode_off = mode_off
        self._status_provider = status_provider
        self._fallback_frames = fallback_frames
        self._stop_timeout = stop_timeout
        self._monitor_interval = monitor_interval
        self._lock = threading.RLock()
        self._state = RecordingState.IDLE
        self._session_id = None
        self._error = None
        self._cancel = None
        self._worker = None
        self._pending_cleanup = []
        self._remaining_cleanup = []
        self._reboot_pending = False
        self._closed = False

    @property
    def _busy(self):
        return (self._state in (RecordingState.STARTING, RecordingState.RECORDING,
                               RecordingState.STOPPING)
                or bool(self._remaining_cleanup) or self._reboot_pending or self._closed)

    def snapshot(self):
        with self._lock:
            return {
                **self._status_provider(),
                "connectToZet230": str(bool(self.zet.is_connected)),
                "writeFromZet230": str(bool(self.zet.is_recording)),
                "state": self._state.value,
                "session_id": self._session_id,
                "error": self._error,
                "can_start": not self._busy,
                "can_stop": (
                    self._state in (RecordingState.STARTING, RecordingState.RECORDING)
                    or (bool(self._remaining_cleanup)
                        and not any(job.is_alive() for job in self._pending_cleanup)
                        and self._state == RecordingState.ERROR)),
                "cameras": {
                    name: {
                        "available": self._camera_available(camera),
                        "recording": bool(camera and camera.is_recording),
                        "error": camera.last_error if camera else None,
                    } for name, camera in self.cameras.items()
                },
            }

    @staticmethod
    def _camera_available(camera):
        return camera is not None and camera.is_available

    @contextmanager
    def inactive(self):
        """Hold the controller lock for a short operation requiring inactive writers."""
        with self._lock:
            if self._busy:
                raise ControllerBusy("Операция недоступна во время записи или остановки")
            yield

    def set_mode(self, enabled):
        with self.inactive():
            (self._mode_on if enabled else self._mode_off)()

    def schedule_reboot(self, action):
        def run():
            try:
                action()
            except Exception as exc:
                with self._lock:
                    self._reboot_pending = False
                    self._state = RecordingState.ERROR
                    self._error = f"Ошибка перезагрузки: {exc}"

        with self.inactive():
            self._reboot_pending = True
            try:
                threading.Thread(target=run, name="reboot", daemon=True).start()
            except Exception:
                self._reboot_pending = False
                raise

    def frames(self, name):
        camera = self.cameras.get(name)
        if self._camera_available(camera):
            return camera.generate_frames()
        return self._fallback_frames()

    def start(self, duration=None):
        with self._lock:
            if self._busy:
                raise ControllerBusy("Сессия записи уже запущена или завершается")
            if duration is not None and duration <= 0:
                raise ValueError("Длительность должна быть положительной")
            self._session_id = uuid.uuid4().hex
            self._error = None
            self._cancel = threading.Event()
            self._state = RecordingState.STARTING
            try:
                self._worker = threading.Thread(
                    target=self._run, args=(self._session_id, self._cancel, duration),
                    name="recording-session", daemon=True)
                self._worker.start()
            except RuntimeError as exc:
                self._state = RecordingState.ERROR
                self._error = str(exc)
                self._worker = None
                self._cancel = None
                raise
            return self.snapshot()

    def stop(self):
        with self._lock:
            if self._state in (RecordingState.STARTING, RecordingState.RECORDING):
                self._state = RecordingState.STOPPING
                self._cancel.set()
            elif self._state == RecordingState.ERROR and self._remaining_cleanup:
                if any(job.is_alive() for job in self._pending_cleanup):
                    raise ControllerBusy("Остановка устройств ещё продолжается")
                self._state = RecordingState.STOPPING
                try:
                    self._worker = threading.Thread(
                        target=self._retry_cleanup, name="recording-cleanup", daemon=True)
                    self._worker.start()
                except RuntimeError as exc:
                    self._state = RecordingState.ERROR
                    self._error = str(exc)
                    self._worker = None
                    raise
            return self.snapshot()

    @staticmethod
    def _ensure_started(name, device):
        if device.last_error:
            raise RuntimeError(f"{name}: {device.last_error}")
        if not device.is_recording:
            raise RuntimeError(f"{name}: запись прервана")

    @staticmethod
    def _check_cancel(cancel):
        if cancel.is_set():
            raise InterruptedError("Запуск записи отменён")

    def _run(self, session_id, cancel, duration):
        errors = []
        cleanup = []
        active = []
        try:
            self.results_dir.mkdir(parents=True, exist_ok=True)

            def prefix(name):
                return str(self.results_dir / f"{name}_{session_id[:12]}_")

            self._check_cancel(cancel)
            cleanup.append(("ZET230", self.zet, self.zet.stopReadADC, self.zet.disconnect))
            self.zet.connect(cancel_event=cancel)
            self._check_cancel(cancel)
            self.zet.startReadADC(prefix("zet230"))
            self._ensure_started("ZET230", self.zet)
            active.append(("ZET230", self.zet))

            self._check_cancel(cancel)
            cleanup.append(("UART", self.uart, self.uart.stop_read, self.uart.close))
            self.uart.start_read(prefix("uart"))
            self._ensure_started("UART", self.uart)
            active.append(("UART", self.uart))

            for name, camera in self.cameras.items():
                self._check_cancel(cancel)
                if self._camera_available(camera):
                    cleanup.append((name, camera, camera.pi_camera_stop, None))
                    camera.pi_camera_start(prefix(name))
                    self._ensure_started(name, camera)
                    active.append((name, camera))

            with self._lock:
                self._check_cancel(cancel)
                self._state = RecordingState.RECORDING
            deadline = time.monotonic() + duration if duration is not None else None
            while not cancel.is_set():
                for name, device in active:
                    self._ensure_started(name, device)
                interval = self._monitor_interval
                if deadline is not None:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        break
                    interval = min(interval, remaining)
                cancel.wait(interval)
        except InterruptedError as exc:
            if not cancel.is_set():
                errors.append(str(exc))
        except Exception as exc:
            errors.append(str(exc) or type(exc).__name__)
        finally:
            with self._lock:
                self._state = RecordingState.STOPPING
            self._finish_cleanup(cleanup, errors, active)

    def _finish_cleanup(self, cleanup, errors, active=()):
        active_names = {name for name, _ in active}
        outcomes = {}

        def stop_device(entry):
            name, device, stop, close = entry
            failure = []
            try:
                stop()
            except Exception as exc:
                failure.append(f"{name}: {exc}")
            finally:
                if close:
                    try:
                        close()
                    except Exception as exc:
                        failure.append(f"{name}: {exc}")
            outcomes[name] = failure

        jobs = []
        remaining = []
        for entry in cleanup:
            try:
                job = threading.Thread(target=stop_device, args=(entry,),
                                       name=f"stop-{entry[0]}", daemon=True)
                job.start()
                jobs.append((entry, job))
            except RuntimeError as exc:
                errors.append(f"{entry[0]}: {exc}")
                remaining.append(entry)
        deadline = time.monotonic() + self._stop_timeout
        for entry, job in jobs:
            job.join(max(0, deadline - time.monotonic()))
            name, device, _, _ = entry
            if job.is_alive():
                errors.append(f"{name}: превышено время остановки")
                remaining.append(entry)
            else:
                failure = outcomes.get(name, [])
                errors.extend(failure)
                if name in active_names and device.last_error:
                    error = f"{name}: {device.last_error}"
                    if error not in errors:
                        errors.append(error)
                if device.is_recording:
                    errors.append(f"{name}: запись не остановлена")
                if device.is_recording or failure:
                    remaining.append(entry)
        with self._lock:
            self._pending_cleanup = [job for _, job in jobs]
            self._remaining_cleanup = remaining
            self._error = " | ".join(errors) or None
            self._state = RecordingState.ERROR if errors or remaining else RecordingState.IDLE

    def _retry_cleanup(self):
        with self._lock:
            cleanup = self._remaining_cleanup[:]
        self._finish_cleanup(cleanup, [])

    def close(self):
        with self._lock:
            self._closed = True
            if self._cancel:
                self._cancel.set()
            worker = self._worker
        if worker:
            worker.join(self._stop_timeout + 1)
            if worker.is_alive():
                raise RuntimeError("Не удалось завершить сессию записи")
        with self._lock:
            errors = [self._error or "Устройства не остановлены"] if self._remaining_cleanup else []
            busy_names = {job.name for job in self._pending_cleanup if job.is_alive()}
        for name, camera in self.cameras.items():
            if camera is not None and f"stop-{name}" not in busy_names:
                try:
                    camera.close()
                except Exception as exc:
                    errors.append(f"{name}: {exc}")
        if errors:
            raise RuntimeError(" | ".join(errors))
