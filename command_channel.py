import socket
import threading
import time

from protocol import zet230_protocol, WIRE_SIZE
from some_help_function import IO_TIMEOUT, close_socket, ones, recv_exact


HEARTBEAT_INTERVAL = 60.0


class command_channel:
    def __init__(self, soc: socket.socket = None, on_error=None):
        self.__socket = soc
        self.__command_protocol = zet230_protocol()
        self._lock = threading.RLock()
        self._closed = threading.Event()
        self._on_error = on_error
        self.last_error = None
        self.ask = False
        self._thread = threading.Thread(target=self.questionAreYouOk, daemon=True)
        self._thread.start()

    def set_socket(self, soc: socket.socket):
        with self._lock:
            self.__socket = soc

    def __messaging(self, request, valid_commands):
        if self._closed.is_set() or self.__socket is None:
            raise ConnectionError("ZET230 command socket is closed")
        deadline = time.monotonic() + IO_TIMEOUT
        data = request.convertSelfToBinaryString()
        try:
            self.__socket.settimeout(IO_TIMEOUT)
            self.__socket.sendall(data)
            reply = zet230_protocol(recv_exact(self.__socket, WIRE_SIZE, deadline=deadline))
            if not reply.DeviceName.startswith('ZET230'):
                raise ConnectionError("Unexpected device in ZET230 command reply")
            if reply.Command not in valid_commands:
                raise ConnectionError(f"Unexpected ZET230 command reply: {reply.Command}")
        except Exception as exc:
            self.last_error = exc
            self.ask = False
            raise
        self.__command_protocol = reply
        return reply

    def getInfo(self) -> zet230_protocol:
        with self._lock:
            return self.__messaging(zet230_protocol(), (0,))

    def putInfo(self, zet230Protocol: zet230_protocol, usefulDataADC=480, channelADC=15,
                channelDAC=0, startADC=1, startDAC=0) -> zet230_protocol:
        with self._lock:
            request = zet230_protocol(zet230Protocol.convertSelfToBinaryString())
            request.setCommand(18)
            request.setRestart(0)
            request.setUsefulDataADC(usefulDataADC)
            request.setChannelADC(channelADC)
            request.setChannelDAC(channelDAC)
            request.setStartADC(startADC)
            request.setStartDAC(startDAC)
            request.setWorkChADC(ones(channelADC))
            request.setModaADC(1)
            request.setRateADC(1)
            reply = self.__messaging(request, (0, 18))
            fields = ('UsefulDataADC', 'ChannelADC', 'ChannelDAC', 'StartADC', 'StartDAC',
                      'WorkChADC', 'ModaADC', 'RateADC')
            for field in fields:
                if getattr(reply, field) != getattr(request, field):
                    self.last_error = ConnectionError(f"ZET230 did not accept {field}")
                    self.ask = False
                    raise self.last_error
            return reply

    def restart(self):
        with self._lock:
            request = zet230_protocol()
            request.setCommand(519)
            request.setRestart(1)
            self.ask = False
            self.__socket.settimeout(IO_TIMEOUT)
            self.__socket.sendall(request.convertSelfToBinaryString())
        self.close()

    def questionAreYouOk(self):
        while not self._closed.wait(HEARTBEAT_INTERVAL):
            try:
                with self._lock:
                    if self.ask and not self._closed.is_set():
                        self.getInfo()
            except Exception as exc:
                if not self._closed.is_set():
                    self.last_error = exc
                    self.ask = False
                    if self._on_error is not None:
                        self._on_error(exc)
                break

    def startReadADC(self, *, heartbeat=True):
        with self._lock:
            result = self.putInfo(self.getInfo(), channelADC=3, startADC=1)
            self.ask = heartbeat
            return result

    def waitReadADC(self):
        with self._lock:
            self.ask = False
            return self.putInfo(self.getInfo(), channelADC=3, startADC=-1)

    def stopReadADC(self):
        with self._lock:
            self.ask = False
            return self.putInfo(self.getInfo(), channelADC=3, startADC=0)

    def close(self):
        self.ask = False
        self._closed.set()
        try:
            close_socket(self.__socket)
            self.__socket = None
        finally:
            if self._thread is not threading.current_thread():
                self._thread.join(IO_TIMEOUT)
                if self._thread.is_alive():
                    raise TimeoutError("ZET230 heartbeat thread did not stop")
