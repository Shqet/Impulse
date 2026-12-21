import io
import os
import zipfile

import pytest
from werkzeug.security import generate_password_hash

from recording_controller import RecordingController
from server import create_app
from test_controller import Device, wait_for


@pytest.fixture
def web(tmp_path):
    zet, uart = Device(), Device()
    controller = RecordingController(tmp_path, zet, uart, {},
                                     monitor_interval=.01, stop_timeout=.1)
    modes = []
    reboots = []
    controller._mode_on = lambda: modes.append(True)
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-secret",
        "PASSWORD_HASH": generate_password_hash("correct-password"),
        "RESULTS_DIR": tmp_path,
        "REBOOT_CALLBACK": lambda: reboots.append(True),
    }, controller=controller)
    yield app, app.test_client(), controller, modes, reboots, tmp_path
    controller.stop()
    controller.close()


def token(client):
    with client.session_transaction() as session:
        return session["csrf"]


def sign_in(client):
    assert client.get("/login").status_code == 200
    response = client.post("/login", data={"csrf_token": token(client), "password": "correct-password"})
    assert response.status_code == 302
    assert "HttpOnly" in response.headers["Set-Cookie"]
    assert "SameSite=Lax" in response.headers["Set-Cookie"]
    return token(client)


def test_missing_credentials_fail_closed(monkeypatch):
    monkeypatch.delenv("IMPULSE_SECRET_KEY", raising=False)
    monkeypatch.delenv("IMPULSE_PASSWORD_HASH", raising=False)
    with pytest.raises(RuntimeError, match="IMPULSE_SECRET_KEY"):
        create_app()


def test_http_socket_auth_and_csrf(web):
    app, client, controller, modes, reboots, _ = web
    socketio = app.extensions["socketio"]
    assert client.get("/").status_code == 302
    for route in ["/update_data", "/stream_data1", "/video_feed_picamera_imp", "/download_all_files"]:
        assert client.get(route).status_code == 401
    assert client.post("/reboot").status_code == 401
    rejected = socketio.test_client(app, flask_test_client=client, namespace="/test")
    assert not rejected.is_connected("/test")
    client.get("/login")
    assert client.post("/login", data={"password": "correct-password"}).status_code == 403
    assert client.post("/login", data={"csrf_token": token(client), "password": "wrong"}).status_code == 401
    csrf = sign_in(client)
    assert client.post("/delete_all_files").status_code == 403
    assert client.get("/delete_all_files").status_code == 405
    assert client.get("/reboot").status_code == 405
    denied = socketio.test_client(app, flask_test_client=client, namespace="/test")
    assert not denied.is_connected("/test")
    operator = socketio.test_client(app, flask_test_client=client, namespace="/test", auth={"csrf": csrf})
    assert operator.is_connected("/test")
    assert not operator.emit("mode1", {"csrf": "wrong"}, namespace="/test", callback=True)["ok"]
    assert modes == []
    assert operator.emit("mode1", {"csrf": csrf}, namespace="/test", callback=True)["ok"]
    assert modes == [True]
    assert client.post("/logout", data={"csrf_token": csrf}).status_code == 302
    assert not operator.emit("mode1", {"csrf": csrf}, namespace="/test", callback=True)["ok"]
    assert modes == [True]


def test_results_only_and_zip(web, monkeypatch):
    _, client, _, _, _, root = web
    csrf = sign_in(client)
    (root / "older.DAT").write_bytes(b"data")
    (root / "newer.bin").write_bytes(b"bin")
    os.utime(root / "older.DAT", (1706745600, 1706745600))
    os.utime(root / "newer.bin", (1735689600, 1735689600))
    (root / "<script>.h264").write_bytes(b"video") if os.name != "nt" else None
    (root / "private.py").write_bytes(b"private")
    subdir = root / "nested"
    subdir.mkdir()
    (subdir / "ignored.DAT").write_bytes(b"ignored")
    try:
        (root / "escape.DAT").symlink_to(root / "private.py")
    except OSError:
        pass
    page = client.get("/reports/").get_data(as_text=True)
    assert page.index("newer.bin") < page.index("older.DAT")
    assert "private.py" not in page
    assert "escape.DAT" not in page
    assert "<script>.h264" not in page
    response = client.get("/reports/older.DAT")
    assert response.data == b"data"
    response.close()
    for path in ("/reports/private.py", "/reports/escape.DAT", "/reports/nested/ignored.DAT",
                 "/reports/../server.py", "/reports/..%5cserver.py"):
        assert client.get(path).status_code == 404
    # Exercise the large-member path without allocating gigabytes of test data.
    monkeypatch.setattr(zipfile, "ZIP64_LIMIT", 32)
    (root / "large.bin").write_bytes(b"x" * 128)
    response = client.get("/download_all_files")
    assert response.status_code == 200
    assert "results.zip" in response.headers["Content-Disposition"]
    with zipfile.ZipFile(io.BytesIO(response.data)) as archive:
        expected = {"older.DAT", "newer.bin", "large.bin"}
        if os.name != "nt":
            expected.add("<script>.h264")
        assert set(archive.namelist()) == expected
        assert archive.read("older.DAT") == b"data"
        assert archive.read("large.bin") == b"x" * 128
    response.close()
    assert client.post("/delete_all_files", data={"csrf_token": csrf}).status_code == 302
    assert not (root / "older.DAT").exists()
    assert (root / "private.py").exists()
    assert (subdir / "ignored.DAT").exists()


def test_recording_guards_visible_across_clients(web):
    app, client, controller, modes, reboots, root = web
    csrf = sign_in(client)
    (root / "active.bin").write_bytes(b"recording")
    socketio = app.extensions["socketio"]
    operator = socketio.test_client(app, flask_test_client=client, namespace="/test", auth={"csrf": csrf})
    command = {"csrf": csrf}
    assert operator.emit("start1", command, namespace="/test", callback=True)["ok"]
    wait_for(controller, "RECORDING")
    second_client = app.test_client()
    second_csrf = sign_in(second_client)
    another = socketio.test_client(app, flask_test_client=second_client, namespace="/test", auth={"csrf": second_csrf})
    assert not another.emit("start10", {"csrf": second_csrf}, namespace="/test", callback=True)["ok"]
    assert not operator.emit("reboot", command, namespace="/test", callback=True)["ok"]
    assert not operator.emit("mode1", command, namespace="/test", callback=True)["ok"]
    assert client.get("/update_data").json["state"] == "RECORDING"
    assert client.get("/reports/active.bin").status_code == 409
    assert client.get("/download_all_files").status_code == 409
    assert client.post("/delete_all_files", data={"csrf_token": csrf}).status_code == 409
    assert client.post("/reboot", data={"csrf_token": csrf}).status_code == 409
    assert modes == [] and reboots == []
    assert (root / "active.bin").exists()
    assert another.emit("stop1", {"csrf": second_csrf}, namespace="/test", callback=True)["ok"]
    wait_for(controller, "IDLE")
    assert client.get("/reports/active.bin").status_code == 200


def test_login_throttling(web):
    _, client, _, _, _, _ = web
    client.get("/login")
    csrf = token(client)
    for _ in range(5):
        assert client.post("/login", data={"csrf_token": csrf, "password": "wrong"}).status_code == 401
    assert client.post("/login", data={"csrf_token": csrf, "password": "wrong"}).status_code == 429
