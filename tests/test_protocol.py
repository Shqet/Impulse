from pathlib import Path
import socket
import struct
import threading
import time

import numpy as np
import pytest

import ADC_channel
from ADC_channel import adcChannel
from command_channel import command_channel
from converted_function import (
    convertBinaryToFloatArray, convertBinaryToUint16, convertUint8ToBinary,
)
from protocol import zet230_protocol
from some_help_function import recv_exact
import ZET230 as zet_module


def packet(command=0):
    result = bytearray(1024)
    result[0:2] = command.to_bytes(2, 'little')
    result[268:274] = b'ZET230'
    return result


class Stream:
    """A TCP-like fragmented stream with optional generated replies."""

    def __init__(self, data=b'', fragment=37, respond=None):
        self.pending = bytearray(data)
        self.fragment = fragment
        self.respond = respond
        self.sent = []
        self.timeout = 1.0
        self.closed = False
        self.eof = False
        self.condition = threading.Condition()

    def settimeout(self, timeout):
        self.timeout = timeout

    def gettimeout(self):
        return self.timeout

    def feed(self, data):
        with self.condition:
            self.pending.extend(data)
            self.condition.notify_all()

    def recv(self, size):
        with self.condition:
            if not self.pending and not self.closed and not self.eof:
                self.condition.wait(self.timeout)
            if self.pending:
                count = min(len(self.pending), size, self.fragment)
                data = bytes(self.pending[:count])
                del self.pending[:count]
                return data
            if self.closed or self.eof:
                return b''
            raise socket.timeout()

    def sendall(self, data):
        self.sent.append(data)
        if self.respond is not None:
            self.feed(self.respond(data))

    def shutdown(self, how):
        self.close()

    def close(self):
        with self.condition:
            self.closed = True
            self.condition.notify_all()


def test_protocol_fixed_width_and_dat_roundtrip():
    raw = packet()
    raw[8:10] = b'\x01\x00'
    raw[18] = 2
    raw[336:352] = struct.pack('<4f', 1.5, -2.25, 0.0, 3.0)
    raw[600] = 0xAB
    protocol = zet230_protocol(raw)
    assert protocol.Restart == 1
    assert protocol.DigitalResolutionADC == [1.5, -2.25, 0.0, 3.0]
    protocol.setStartADC(-1)
    protocol.setChannelADC(np.uint16(0xABCD))
    protocol.setWorkChADC(np.uint8(2))
    protocol.setRateADC(65535)
    result = protocol.convertSelfToBinaryString()
    assert len(result) == 1024
    assert result[4:6] == b'\xff\xff'
    assert result[18:19] == b'\x02'
    assert result[20:24] == b'\xcd\xab\x00\x00'
    assert result[36:38] == b'\x02\x00'
    assert result[188:190] == b'\xff\xff'
    assert result[600] == 0xAB
    header = protocol.convertSelfToBinary512String()
    assert len(header) == 512
    parsed = zet230_protocol(header)
    assert parsed.convertSelfToBinaryString() == header + bytes(512)


@pytest.mark.parametrize('length', [0, 511, 513, 1023, 1025])
def test_protocol_rejects_wrong_length(length):
    with pytest.raises(ValueError):
        zet230_protocol(bytes(length))


@pytest.mark.parametrize('setter,value', [
    ('setCommand', 65536), ('setChannelADC', -1), ('setStartADC', 32768),
    ('setStartDAC', -32769), ('setWorkChADC', 65536),
])
def test_protocol_rejects_range(setter, value):
    protocol = zet230_protocol()
    with pytest.raises(ValueError):
        getattr(protocol, setter)(value)


def test_conversion_width_and_endianness():
    assert convertUint8ToBinary(255) == b'\xff'
    assert convertBinaryToUint16(b'\x00\x80') == 32768
    assert convertBinaryToFloatArray(struct.pack('<2f', 1, -4)) == [1, -4]
    with pytest.raises(ValueError):
        convertBinaryToUint16(b'\0')
    with pytest.raises(ValueError):
        convertUint8ToBinary(256)


def test_recv_exact_fragmentation_and_eof():
    stream = Stream(b'abcde', fragment=2)
    assert recv_exact(stream, 5) == b'abcde'
    stream.eof = True
    with pytest.raises(EOFError):
        recv_exact(stream, 1)


def test_command_putinfo_sends_new_settings_and_checks_reply():
    def respond(data):
        if data[0:2] == b'\0\0':
            return packet()
        result = bytearray(data)
        result[268:274] = b'ZET230'
        return result

    stream = Stream(respond=respond)
    channel = command_channel(stream)
    try:
        reply = channel.startReadADC()
        assert len(stream.sent) == 2
        putinfo = zet230_protocol(stream.sent[1])
        assert putinfo.Command == 18
        assert putinfo.ChannelADC == 3
        assert putinfo.WorkChADC == 2
        assert reply.StartADC == 1
        assert all(len(data) == 1024 for data in stream.sent)
        channel.waitReadADC()
        assert zet230_protocol(stream.sent[-1]).StartADC == -1
        channel.stopReadADC()
        assert zet230_protocol(stream.sent[-1]).StartADC == 0
    finally:
        channel.close()
    assert not channel._thread.is_alive()


def test_invalid_putinfo_response_fails():
    stream = Stream(respond=lambda data: packet())
    channel = command_channel(stream)
    try:
        with pytest.raises(ConnectionError, match='did not accept'):
            channel.startReadADC()
    finally:
        channel.close()


def test_adc_fragmentation_eleven_zero_frames_and_unique_dat(tmp_path):
    prefix = str(tmp_path / 'result')
    first = b'\x11' * 1024
    second = b'\x22' * 1024
    data = first + bytes(1024 * 10) + second + bytes(1024 * 11)
    channel = adcChannel(Stream(data, fragment=127))
    path1 = channel.readBegin(bytes(512), prefix)
    assert channel.wait(2)
    assert channel.last_error is None
    assert path1.read_bytes() == bytes(512) + first + second

    # A pre-existing DAT with the same timestamp must survive a new recording.
    channel.setSocket(Stream(data, fragment=500))
    path2 = channel.readBegin(bytes(512), prefix)
    assert channel.wait(2)
    assert path2 != path1
    assert path1.read_bytes() == path2.read_bytes()


def test_adc_partial_eof_keeps_complete_frames(tmp_path):
    stream = Stream(b'\x01' * 1100, fragment=100)
    stream.eof = True
    channel = adcChannel(stream)
    path = channel.readBegin(bytes(512), str(tmp_path / 'partial'))
    assert channel.wait(2)
    assert isinstance(channel.last_error, EOFError)
    assert path.stat().st_size == 512 + 1024


def test_zet_record_and_stop_closes_transports(tmp_path, monkeypatch):
    adc = Stream(fragment=73)
    cap = Stream()
    power = []
    stop_callbacks = []
    started = threading.Event()

    def respond(data):
        if data[0:2] == b'\0\0':
            return packet()
        request = zet230_protocol(data)
        if request.StartADC == 1:
            adc.feed(b'\x42' * 1024)
        elif request.StartADC == -1:
            adc.feed(b'\x43' * 1024 + bytes(1024 * 11))
        return data

    command = Stream(respond=respond)
    monkeypatch.setattr(zet_module, 'zet230_on', lambda: power.append('on'))
    monkeypatch.setattr(zet_module, 'zet230_off', lambda: power.append('off'))
    monkeypatch.setattr(zet_module, 'connect_to_command_socket', lambda *args: command)
    monkeypatch.setattr(zet_module, 'connect_to_adc_socket', lambda *args: adc)
    monkeypatch.setattr(zet_module, 'connect_to_cap_socket', lambda *args: cap)
    device = zet_module.ZET230()
    assert power == []
    device.connect_function_to_start_read(started.set)
    device.connect_function_to_stop_read(lambda: stop_callbacks.append('stopped'))
    device.connect()
    path = device.startReadADC(str(tmp_path / 'test'))
    assert started.wait(2)
    device.stopReadADC()
    assert path.read_bytes()[512:] == b'\x42' * 1024 + b'\x43' * 1024
    assert not device.is_recording
    assert not device.is_connected
    assert device.last_error is None
    assert power == ['on', 'off']
    assert command.closed and adc.closed and cap.closed
    assert stop_callbacks == ['stopped']
    device.stopReadADC()
    device.disconnect()
    assert power == ['on', 'off']


def test_connect_cancellation_rolls_back(monkeypatch):
    command = Stream()
    cancel = threading.Event()
    power = []

    def fail(*args):
        cancel.set()
        raise ConnectionRefusedError()

    monkeypatch.setattr(zet_module, 'zet230_on', lambda: power.append('on'))
    monkeypatch.setattr(zet_module, 'zet230_off', lambda: power.append('off'))
    monkeypatch.setattr(zet_module, 'connect_to_command_socket', lambda *args: command)
    monkeypatch.setattr(zet_module, 'connect_to_adc_socket', fail)
    device = zet_module.ZET230()
    with pytest.raises(InterruptedError):
        device.connect(cancel_event=cancel)
    assert command.closed
    assert power == ['on', 'off']
    assert not device.is_connected


def test_adc_concurrent_begin_rejects_second_writer(tmp_path):
    channel = adcChannel(Stream())
    barrier = threading.Barrier(2)
    outcomes = []

    def begin():
        barrier.wait()
        try:
            outcomes.append(channel.readBegin(bytes(512), str(tmp_path / 'same')))
        except RuntimeError as exc:
            outcomes.append(exc)

    threads = [threading.Thread(target=begin) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(2)
    channel.abort()
    assert channel.wait(2)
    assert sum(isinstance(item, Path) for item in outcomes) == 1
    assert sum(isinstance(item, RuntimeError) for item in outcomes) == 1
    assert len(list(tmp_path.glob('*.DAT'))) == 1


def test_recv_exact_cancellable_and_bounded():
    stream = Stream(fragment=2)
    cancel = threading.Event()
    cancel.set()
    with pytest.raises(InterruptedError):
        recv_exact(stream, 1024, deadline=time.monotonic() + 1, cancel_event=cancel)
    start = time.monotonic()
    with pytest.raises(TimeoutError):
        recv_exact(stream, 1024, deadline=start + 0.03)
    assert time.monotonic() - start < 0.5


def test_connect_deadline_retries_without_leaking(monkeypatch):
    created = []
    power = []

    def command_socket(*args):
        stream = Stream()
        created.append(stream)
        return stream

    def fail(*args):
        raise ConnectionRefusedError()

    monkeypatch.setattr(zet_module, 'CONNECT_TIMEOUT', 0.05)
    monkeypatch.setattr(zet_module, 'RETRY_INTERVAL', 0.01)
    monkeypatch.setattr(zet_module, 'zet230_on', lambda: power.append('on'))
    monkeypatch.setattr(zet_module, 'zet230_off', lambda: power.append('off'))
    monkeypatch.setattr(zet_module, 'connect_to_command_socket', command_socket)
    monkeypatch.setattr(zet_module, 'connect_to_adc_socket', fail)
    device = zet_module.ZET230()
    start = time.monotonic()
    with pytest.raises(TimeoutError):
        device.connect()
    assert time.monotonic() - start < 0.5
    assert len(created) >= 2
    assert all(item.closed for item in created)
    assert power == ['on', 'off']


def test_adc_drain_has_deadline(tmp_path, monkeypatch):
    monkeypatch.setattr(ADC_channel, 'ADC_DRAIN_TIMEOUT', 0.04)
    monkeypatch.setattr(ADC_channel, 'POLL_INTERVAL', 0.01)
    channel = adcChannel(Stream(fragment=3))
    channel.readBegin(bytes(512), str(tmp_path / 'deadline'))
    channel.begin_drain()
    assert channel.wait(1)
    assert isinstance(channel.last_error, TimeoutError)


def test_stop_waits_for_finish_callback_and_disallows_new_connection(tmp_path, monkeypatch):
    adc = Stream()
    cap = Stream()
    callback_entered = threading.Event()
    callback_release = threading.Event()

    def respond(data):
        if data[:2] == b'\0\0':
            return packet()
        if zet230_protocol(data).StartADC == -1:
            adc.feed(bytes(11 * 1024))
        return data

    command = Stream(respond=respond)
    monkeypatch.setattr(zet_module, 'zet230_on', lambda: None)
    monkeypatch.setattr(zet_module, 'zet230_off', lambda: None)
    monkeypatch.setattr(zet_module, 'connect_to_command_socket', lambda *args: command)
    monkeypatch.setattr(zet_module, 'connect_to_adc_socket', lambda *args: adc)
    monkeypatch.setattr(zet_module, 'connect_to_cap_socket', lambda *args: cap)
    device = zet_module.ZET230()

    def end():
        callback_entered.set()
        callback_release.wait(2)

    device.connect_function_to_stop_read(end)
    device.connect()
    device.startReadADC(str(tmp_path / 'test'))
    first = threading.Thread(target=device.stopReadADC)
    second = threading.Thread(target=device.stopReadADC)
    first.start()
    try:
        assert callback_entered.wait(2)
        assert device.is_recording
        assert first.is_alive()
        with pytest.raises(RuntimeError, match='still finishing'):
            device.connect()
        second.start()
        second.join(0.02)
        assert second.is_alive()
    finally:
        callback_release.set()
        first.join(2)
        if second.ident is not None:
            second.join(2)
    assert not first.is_alive() and not second.is_alive()
    assert not device.is_recording


def test_heartbeat_error_ends_recording_and_closes_device(tmp_path, monkeypatch):
    import command_channel as command_module

    adc, cap = Stream(), Stream()
    power = []
    stopped = threading.Event()
    gets = 0

    def respond(data):
        nonlocal gets
        if data[:2] == b'\0\0':
            gets += 1
            result = packet()
            if gets > 1:
                result[268:274] = b'BADDEV'
            return result
        return data

    command = Stream(respond=respond)
    monkeypatch.setattr(command_module, 'HEARTBEAT_INTERVAL', 0.02)
    monkeypatch.setattr(ADC_channel, 'POLL_INTERVAL', 0.01)
    monkeypatch.setattr(zet_module, 'zet230_on', lambda: power.append('on'))
    monkeypatch.setattr(zet_module, 'zet230_off', lambda: power.append('off'))
    monkeypatch.setattr(zet_module, 'connect_to_command_socket', lambda *args: command)
    monkeypatch.setattr(zet_module, 'connect_to_adc_socket', lambda *args: adc)
    monkeypatch.setattr(zet_module, 'connect_to_cap_socket', lambda *args: cap)
    device = zet_module.ZET230()
    device.connect_function_to_stop_read(stopped.set)
    device.connect()
    device.startReadADC(str(tmp_path / 'heartbeat'))
    assert stopped.wait(2)
    device.disconnect()
    assert isinstance(device.last_error, ConnectionError)
    assert not device.is_recording
    assert power == ['on', 'off']
    assert command.closed and adc.closed and cap.closed


def test_putinfo_preserves_unspecified_protocol_fields():
    original = packet()
    original[28:32] = b'\x02\x00\x00\x00'
    original[40:42] = b'\x03\x00'
    original[600] = 33
    stream = Stream(respond=lambda data: data)
    command = command_channel(stream)
    try:
        result = command.putInfo(zet230_protocol(original), channelADC=3)
        sent = stream.sent[0]
        assert sent[28:32] == original[28:32]
        assert sent[40:42] == original[40:42]
        assert sent[600] == 33
        assert result.ICPChannel == 2
    finally:
        command.close()
