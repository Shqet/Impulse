import sys
import threading
import time
from unittest.mock import MagicMock

from werkzeug.security import generate_password_hash

import ZET230 as zet_module
from protocol import zet230_protocol
from server import create_app
from test_controller import wait_for
from test_protocol import Stream, packet
from test_web import sign_in
from uart1 import uart1


def test_operator_recording_through_real_adapters(tmp_path, monkeypatch):
    adc = Stream(fragment=127)
    cap = Stream()
    power = []
    uart_read = threading.Event()

    def reply(data):
        request = zet230_protocol(data)
        if request.Command == 0:
            return packet()
        if request.StartADC == 1:
            adc.feed(b"\x12" * 1024)
        elif request.StartADC == -1:
            adc.feed(b"\x34" * 1024 + bytes(11 * 1024))
        return data

    command = Stream(respond=reply, fragment=53)
    monkeypatch.setattr(zet_module, "zet230_on", lambda: power.append("on"))
    monkeypatch.setattr(zet_module, "zet230_off", lambda: power.append("off"))
    monkeypatch.setattr(zet_module, "connect_to_command_socket", lambda *args: command)
    monkeypatch.setattr(zet_module, "connect_to_adc_socket", lambda *args: adc)
    monkeypatch.setattr(zet_module, "connect_to_cap_socket", lambda *args: cap)

    # Block the optional camera backend and substitute only the physical UART port.
    monkeypatch.setitem(sys.modules, "cv2", None)
    port = MagicMock()

    def read(size):
        uart_read.set()
        time.sleep(0.01)
        return b"u"

    port.read.side_effect = read
    monkeypatch.setattr(uart1, "port_open", lambda self, name: port)

    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "integration-test-secret",
        "PASSWORD_HASH": generate_password_hash("correct-password"),
        "RESULTS_DIR": tmp_path,
    })
    controller = app.extensions["recording_controller"]
    client = app.test_client()
    csrf = sign_in(client)
    socket = app.extensions["socketio"].test_client(
        app, flask_test_client=client, namespace="/test", auth={"csrf": csrf}
    )
    try:
        assert socket.emit("start1", {"csrf": csrf}, namespace="/test", callback=True)["ok"]
        status = wait_for(controller, "RECORDING")
        assert status["connectToZet230"] == "True"
        assert status["writeFromZet230"] == "True"
        assert uart_read.wait(1)
        assert client.get("/download_all_files").status_code == 409
        assert socket.emit("stop1", {"csrf": csrf}, namespace="/test", callback=True)["ok"]
        status = wait_for(controller, "IDLE")
        assert status["connectToZet230"] == "False"
        assert status["writeFromZet230"] == "False"
        assert power == ["on", "off"]
        assert command.closed and adc.closed and cap.closed
        port.close.assert_called_once()
        dat, = tmp_path.glob("*.DAT")
        binary, = tmp_path.glob("*.bin")
        assert zet230_protocol(dat.read_bytes()[:512]).ChannelADC == 3
        assert dat.read_bytes()[512:] == b"\x12" * 1024 + b"\x34" * 1024
        assert binary.read_bytes().startswith(b"u")
        response = client.get("/reports/" + dat.name)
        try:
            assert response.data == dat.read_bytes()
        finally:
            response.close()
    finally:
        socket.disconnect(namespace="/test")
        controller.stop()
        controller.close()
