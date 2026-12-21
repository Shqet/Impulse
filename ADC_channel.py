import datetime
import logging
from pathlib import Path
import socket
import threading
import time

from protocol import DAT_HEADER_SIZE, WIRE_SIZE
from some_help_function import checkNullByteArray, POLL_INTERVAL


ADC_READ_TIMEOUT = 10.0
ADC_DRAIN_TIMEOUT = 10.0
logger = logging.getLogger(__name__)


class adcChannel:
    def __init__(self, soc: socket.socket = None):
        self.socket = soc
        self.__start_read_message = []
        self.__stop_read_message = []
        self._thread = None
        self._start_lock = threading.Lock()
        self._abort = threading.Event()
        self._stop_requested = threading.Event()
        self._drain_deadline = None
        self.last_error = None
        self.path = None

    @property
    def is_recording(self):
        return self._thread is not None and self._thread.is_alive()

    @property
    def is_stopping(self):
        return self._stop_requested.is_set()

    def setSocket(self, soc: socket.socket):
        self.socket = soc

    def connect_function_to_start_read(self, function: callable):
        if function not in self.__start_read_message:
            self.__start_read_message.append(function)

    def connect_function_to_stop_read(self, function: callable):
        if function not in self.__stop_read_message:
            self.__stop_read_message.append(function)

    def disconnect_function_to_start_read(self, function: callable):
        self.__start_read_message.remove(function)

    def disconnect_function_to_stop_read(self, function: callable):
        self.__stop_read_message.remove(function)

    def disconnect_all(self):
        self.__start_read_message.clear()
        self.__stop_read_message.clear()

    def _notify(self, callbacks):
        for callback in tuple(callbacks):
            try:
                callback()
            except Exception:
                logger.exception("ADC callback failed")

    def readBegin(self, file_head: bytes = b'', result_filename: str = "result"):
        with self._start_lock:
            return self._begin(file_head, result_filename)

    def _begin(self, file_head, result_filename):
        if self.is_recording:
            raise RuntimeError("ADC recording is already running")
        if len(file_head) != DAT_HEADER_SIZE:
            raise ValueError("A DAT header must contain exactly 512 bytes")
        self.last_error = None
        self._abort.clear()
        self._stop_requested.clear()
        self._drain_deadline = None
        prefix = f"{result_filename}_{datetime.datetime.now():%d-%m-%Y_%H-%M-%S}"
        suffix = 0
        while True:
            path = Path(f"{prefix}_{suffix}.DAT" if suffix else f"{prefix}.DAT")
            try:
                file = path.open('xb')
                break
            except FileExistsError:
                suffix += 1
        try:
            file.write(file_head)
            file.flush()
            self.path = path
            self._thread = threading.Thread(target=self.__read, args=(file,), daemon=True)
            self._thread.start()
        except BaseException:
            file.close()
            path.unlink()
            raise
        return path

    def mark_stopping(self):
        self._stop_requested.set()

    def begin_drain(self):
        self.mark_stopping()
        self._drain_deadline = time.monotonic() + ADC_DRAIN_TIMEOUT

    def abort(self, error=None):
        with self._start_lock:
            if error is not None and self.last_error is None:
                self.last_error = error
            self._abort.set()

    def wait(self, timeout=None):
        with self._start_lock:
            thread = self._thread
        if thread is None or thread is threading.current_thread():
            return True
        thread.join(timeout)
        return not thread.is_alive()

    def __read(self, file):
        try:
            with file:
                self._notify(self.__start_read_message)
                self._read_frames(file)
        except Exception as exc:
            if self.last_error is None:
                self.last_error = exc
        finally:
            self._notify(self.__stop_read_message)

    def _read_frames(self, file):
        pending = bytearray()
        count_null = 0
        idle_deadline = time.monotonic() + ADC_READ_TIMEOUT
        self.socket.settimeout(POLL_INTERVAL)
        while not self._abort.is_set():
            now = time.monotonic()
            if self._drain_deadline is not None and now >= self._drain_deadline:
                raise TimeoutError("ZET230 ADC did not finish draining")
            if now >= idle_deadline:
                raise TimeoutError("Timed out receiving ADC data")
            try:
                chunk = self.socket.recv(WIRE_SIZE - len(pending))
            except socket.timeout:
                continue
            if not chunk:
                if self._stop_requested.is_set() and not pending:
                    return
                raise EOFError(f"ADC connection closed with {len(pending)} bytes buffered")
            pending.extend(chunk)
            if len(pending) < WIRE_SIZE:
                continue
            idle_deadline = time.monotonic() + ADC_READ_TIMEOUT
            if checkNullByteArray(pending):
                count_null += 1
                if count_null > 10:
                    return
            else:
                count_null = 0
                file.write(pending)
            pending.clear()
