import logging
import threading
import time

from ADC_channel import adcChannel, ADC_DRAIN_TIMEOUT
from command_channel import command_channel
from protocol import zet230_protocol
from some_help_function import (
    CONNECT_TIMEOUT, IO_TIMEOUT, check_cancelled, close_socket,
    connect_to_command_socket, connect_to_adc_socket, connect_to_cap_socket,
)
from zet230_nutrition import zet230_on, zet230_off


logger = logging.getLogger(__name__)
RETRY_INTERVAL = 0.25
FINISH_TIMEOUT = ADC_DRAIN_TIMEOUT + 2 * IO_TIMEOUT + 2


class _CancelEvents:
    def __init__(self, *events):
        self._events = events

    def is_set(self):
        return any(event is not None and event.is_set() for event in self._events)


class ZET230:
    def __init__(self):
        self.__command_socket = None
        self.__adc_socket = None
        self.__cap_socket = None
        self.__adc_channel = None
        self._finishing_channel = None
        self.__command_channel = None
        self.__successful_connect_message = []
        self.__disconnect_message = []
        self.__start_read_adc_message = []
        self.__stop_read_adc_message = []
        self._lock = threading.RLock()
        self._connect_cancel = threading.Event()
        self._powered = False
        self._connected = False
        self._last_error = None
        self.zet230 = zet230_protocol()
        self.ExpectationFlag = False

    @property
    def is_recording(self):
        channel = self.__adc_channel
        finishing = self._finishing_channel
        return ((channel is not None and channel.is_recording)
                or (finishing is not None and finishing.is_recording))

    @property
    def is_connected(self):
        return self._connected

    @property
    def last_error(self):
        channel = self.__adc_channel
        command = self.__command_channel
        if channel is not None and channel.last_error is not None:
            return channel.last_error
        if command is not None and command.last_error is not None:
            return command.last_error
        return self._last_error

    def _notify(self, callbacks):
        for callback in tuple(callbacks):
            try:
                callback()
            except Exception:
                logger.exception("ZET230 callback failed")

    def add_start_read_adc_message(self):
        if self.__adc_channel is not None:
            for callback in self.__start_read_adc_message:
                self.__adc_channel.connect_function_to_start_read(callback)

    def add_stop_read_adc_message(self):
        if self.__adc_channel is not None:
            for callback in self.__stop_read_adc_message:
                self.__adc_channel.connect_function_to_stop_read(callback)

    def connect_function_to_start_read(self, function: callable):
        if function not in self.__start_read_adc_message:
            self.__start_read_adc_message.append(function)

    def connect_function_to_stop_read(self, function: callable):
        if function not in self.__stop_read_adc_message:
            self.__stop_read_adc_message.append(function)

    def disconnect_function_to_start_read(self, function: callable):
        self.__start_read_adc_message.remove(function)

    def disconnect_function_to_stop_read(self, function: callable):
        self.__stop_read_adc_message.remove(function)

    def connect_function_to_successful_connect(self, function: callable):
        self.__successful_connect_message.append(function)

    def connect_function_to_disconnect(self, function: callable):
        self.__disconnect_message.append(function)

    def disconnect_function_to_successful_connect(self, function: callable):
        self.__successful_connect_message.remove(function)

    def disconnect_function_to_disconnect(self, function: callable):
        self.__disconnect_message.remove(function)

    def disconnect_all(self):
        self.__successful_connect_message.clear()
        self.__disconnect_message.clear()

    def _close_transports(self):
        command = self.__command_channel
        if self.__adc_channel is not None and self.__adc_channel.is_recording:
            self._finishing_channel = self.__adc_channel
        sockets = (("_ZET230__adc_socket", self.__adc_socket),
                   ("_ZET230__cap_socket", self.__cap_socket))
        if command is None:
            sockets += (("_ZET230__command_socket", self.__command_socket),)
        self.__command_channel = None
        self.__adc_channel = None
        self.__command_socket = None
        self.__adc_socket = None
        self.__cap_socket = None
        first_error = None
        if command is not None:
            try:
                command.close()
            except Exception as exc:
                self.__command_channel = command
                first_error = exc
        for attribute, sock in sockets:
            try:
                close_socket(sock)
            except Exception as exc:
                setattr(self, attribute, sock)
                if first_error is None:
                    first_error = exc
        return first_error

    def _disconnect_locked(self):
        was_connected = self._connected
        self._connected = False
        error = self._close_transports()
        if self._powered:
            try:
                zet230_off()
                self._powered = False
            except Exception as exc:
                if error is None:
                    error = exc
        if error is not None and self._last_error is None:
            self._last_error = error
        if was_connected:
            self._notify(self.__disconnect_message)
        return error

    def recconect(self):
        self.disconnect()
        self.connect()

    def connect(self, cancel_event=None):
        with self._lock:
            if self._connected:
                return
            if self._finishing_channel is not None and self._finishing_channel.is_recording:
                raise RuntimeError("Previous ZET230 recording is still finishing")
            self._finishing_channel = None
            if self._powered or any((self.__command_channel, self.__command_socket,
                                     self.__adc_socket, self.__cap_socket)):
                error = self._disconnect_locked()
                if error is not None:
                    raise error
            self._connect_cancel.clear()
            cancel = _CancelEvents(self._connect_cancel, cancel_event)
            self._last_error = None
            deadline = time.monotonic() + CONNECT_TIMEOUT
            try:
                check_cancelled(cancel)
                self._powered = True
                zet230_on()
                while True:
                    check_cancelled(cancel)
                    try:
                        self.__command_socket = connect_to_command_socket(deadline, cancel)
                        self.__adc_socket = connect_to_adc_socket(deadline, cancel)
                        self.__cap_socket = connect_to_cap_socket(deadline, cancel)
                        check_cancelled(cancel)
                        break
                    except (OSError, EOFError) as exc:
                        cleanup_error = self._close_transports()
                        if cleanup_error is not None:
                            raise cleanup_error from exc
                        check_cancelled(cancel)
                        remaining = deadline - time.monotonic()
                        if remaining <= 0:
                            raise TimeoutError("ZET230 connection timed out") from exc
                        self._connect_cancel.wait(min(RETRY_INTERVAL, remaining))

                channel = adcChannel(self.__adc_socket)
                self.__adc_channel = channel
                self.__command_channel = command_channel(self.__command_socket, on_error=channel.abort)
                self._connected = True
                self._notify(self.__successful_connect_message)
            except BaseException as exc:
                self._last_error = exc
                self._disconnect_locked()
                raise

    def startReadADC(self, result_filename='result'):
        with self._lock:
            if not self._connected:
                raise ConnectionError("ZET230 is not connected")
            if self.is_recording:
                raise RuntimeError("ZET230 ADC is already recording")
            self._last_error = None
            channel = self.__adc_channel
            self.add_start_read_adc_message()
            channel.connect_function_to_stop_read(self.finishReadADC)
            self.add_stop_read_adc_message()
            try:
                self.zet230 = self.__command_channel.startReadADC(heartbeat=False)
                path = channel.readBegin(self.zet230.convertSelfToBinary512String(),
                                         result_filename=result_filename)
                self.__command_channel.ask = True
                return path
            except Exception as exc:
                self._last_error = exc
                if self.__command_channel.last_error is None:
                    try:
                        self.__command_channel.stopReadADC()
                    except Exception:
                        logger.exception("Failed to stop ZET230 after recording start failed")
                self._disconnect_locked()
                raise

    def stopReadADC(self):
        with self._lock:
            channel = self.__adc_channel
            if channel is not None and channel.is_recording and not channel.is_stopping:
                channel.mark_stopping()
                try:
                    self.__command_channel.waitReadADC()
                    channel.begin_drain()
                except Exception as exc:
                    self._last_error = exc
                    channel.abort(exc)
            elif channel is None or not channel.is_recording:
                channel = self._finishing_channel
                if channel is None or not channel.is_recording:
                    return

        if not channel.wait(FINISH_TIMEOUT):
            error = TimeoutError("ZET230 ADC reader did not stop")
            channel.abort(error)
            self._last_error = error
            close_socket(channel.socket)
            if not channel.wait(2 * IO_TIMEOUT + 2):
                raise error
        if self._last_error is not None:
            raise self._last_error

    def finishReadADC(self):
        with self._lock:
            channel = self.__adc_channel
            command = self.__command_channel
            if channel is None:
                return
            if self._last_error is None:
                self._last_error = channel.last_error or command.last_error
            try:
                if command.last_error is None:
                    command.stopReadADC()
            except Exception as exc:
                if self._last_error is None:
                    self._last_error = exc
            finally:
                self._disconnect_locked()

    def disconnect(self):
        self._connect_cancel.set()
        with self._lock:
            channel = self.__adc_channel
            if channel is not None and channel.is_recording:
                channel.mark_stopping()
                channel.abort()
            if channel is None:
                channel = self._finishing_channel
        if channel is not None and not channel.wait(2 * IO_TIMEOUT + 2):
            close_socket(channel.socket)
            if not channel.wait(2 * IO_TIMEOUT + 2):
                error = TimeoutError("ZET230 ADC reader did not close")
                self._last_error = error
                raise error
        with self._lock:
            error = self._disconnect_locked()
            if error is not None:
                raise error

    def restart(self):
        with self._lock:
            if self.__command_channel is None:
                raise ConnectionError("ZET230 is not connected")
            if self.is_recording:
                raise RuntimeError("Cannot restart ZET230 while recording")
            try:
                self.__command_channel.restart()
            finally:
                self._disconnect_locked()
        self.connect()

    def cap_socket_trigger(self):
        # Kept for callers explicitly polling the CAP connection.
        while self._connected:
            sock = self.__cap_socket
            if sock is None:
                return
            try:
                if not sock.recv(1024):
                    return
            except (TimeoutError, OSError):
                pass
            if self._connect_cancel.wait(30):
                return
