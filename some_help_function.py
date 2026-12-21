import operator
import socket
import time

from global_variables import zet230IP, commandPort, ADC_Port, CAP_Port

FRAME_SIZE = 1024
IO_TIMEOUT = 5.0
CONNECT_TIMEOUT = 30.0
POLL_INTERVAL = 0.25


def checkNullByteArray(byteStr: bytes) -> bool:
    return len(byteStr) == FRAME_SIZE and not any(byteStr)


def ones(n):
    number = operator.index(n)
    if number < 0:
        raise ValueError("Channel mask must be non-negative")
    return number.bit_count()


def check_cancelled(cancel_event):
    if cancel_event is not None and cancel_event.is_set():
        raise InterruptedError("ZET230 connection cancelled")


def recv_exact(sock, size, *, deadline=None, cancel_event=None):
    """Read one complete packet from a TCP byte stream."""
    data = bytearray()
    original_timeout = sock.gettimeout()
    try:
        while len(data) < size:
            check_cancelled(cancel_event)
            if deadline is not None:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError(f"Timed out receiving {size} bytes")
                sock.settimeout(min(POLL_INTERVAL, remaining))
            try:
                chunk = sock.recv(size - len(data))
            except socket.timeout:
                if deadline is None:
                    raise
                continue
            if not chunk:
                raise EOFError(f"Connection closed after {len(data)} of {size} bytes")
            data.extend(chunk)
        return bytes(data)
    finally:
        if deadline is not None:
            sock.settimeout(original_timeout)


def close_socket(sock):
    if sock is None:
        return
    try:
        sock.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass
    finally:
        sock.close()


def _connect_socket(port, deadline, cancel_event):
    if deadline is None:
        deadline = time.monotonic() + CONNECT_TIMEOUT
    check_cancelled(cancel_event)
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("ZET230 connection timed out")
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        # A fresh socket is used for each retry. Port greetings have the same
        # fixed size as the instrument's command and ADC packets.
        sock.settimeout(min(1.0, remaining))
        sock.connect((zet230IP, port))
        recv_exact(sock, FRAME_SIZE, deadline=deadline, cancel_event=cancel_event)
        sock.settimeout(IO_TIMEOUT)
        return sock
    except BaseException:
        sock.close()
        raise


def connect_to_command_socket(deadline=None, cancel_event=None):
    return _connect_socket(commandPort, deadline, cancel_event)


def connect_to_adc_socket(deadline=None, cancel_event=None):
    return _connect_socket(ADC_Port, deadline, cancel_event)


def connect_to_cap_socket(deadline=None, cancel_event=None):
    return _connect_socket(CAP_Port, deadline, cancel_event)
