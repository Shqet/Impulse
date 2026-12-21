"""Authenticated web interface for Impulse."""
import datetime
import hmac
import json
import os
import secrets
import shutil
import signal
import stat
import subprocess
import tempfile
import threading
import time
import zipfile
from pathlib import Path

from flask import (Flask, Response, abort, jsonify, redirect, render_template,
                   request, send_file, session, url_for)
from flask_socketio import SocketIO
from werkzeug.security import check_password_hash

from global_variables import (RESULTS_DIR, SERVER_HOST, SERVER_PORT, CAMERA_NUMBERS,
                              CAMERA_WIDTH, CAMERA_HEIGHT, CAMERA_FRAME_RATE)
from recording_controller import ControllerBusy, RecordingController

RESULT_SUFFIXES = {".dat", ".avi", ".bin", ".h264"}


def build_controller(results_dir):
    from ZET230 import ZET230
    from uart1 import uart1
    from pi_camera_class import Picamera, generate_frames
    from zet230_nutrition import mode_on, mode_off
    from statuses import getStatuses

    cameras = {
        name: Picamera(camera_number=number, width=CAMERA_WIDTH,
                       height=CAMERA_HEIGHT, frame_rate=CAMERA_FRAME_RATE)
        for name, number in zip(("imp_cam", "fly_cam"), CAMERA_NUMBERS)
    }
    return RecordingController(results_dir, ZET230(), uart1(), cameras,
                               mode_on=mode_on, mode_off=mode_off,
                               status_provider=getStatuses, fallback_frames=generate_frames)


def _reboot_device():
    time.sleep(5)
    subprocess.run(["sudo", "reboot"], check=True, timeout=30)


def _result_path(directory, name):
    # Results are created directly in the configured directory.
    if (not name or "/" in name or "\\" in name or ":" in name or "\x00" in name
            or Path(name).suffix.lower() not in RESULT_SUFFIXES):
        return None
    path = directory / name
    try:
        if stat.S_ISREG(path.lstat().st_mode):
            return path
    except OSError:
        pass
    return None


def _open_result(path):
    """Open a regular result file without following a substituted symlink."""
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode):
        raise FileNotFoundError(path)
    flags = (os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
             | getattr(os, "O_NONBLOCK", 0))
    handle = os.open(path, flags)
    try:
        opened = os.fstat(handle)
        after = path.lstat()
        if (not stat.S_ISREG(after.st_mode)
                or not os.path.samestat(before, opened)
                or not os.path.samestat(after, opened)):
            raise FileNotFoundError(path)
        return os.fdopen(handle, "rb")
    except Exception:
        os.close(handle)
        raise


def _results(directory):
    if directory.exists():
        for entry in directory.iterdir():
            path = _result_path(directory, entry.name)
            if path:
                yield path


def _readable_size(size):
    for unit in ("Б", "КБ", "МБ", "ГБ", "ТБ"):
        if size < 1024 or unit == "ТБ":
            return f"{size:.1f} {unit}"
        size /= 1024


def create_app(config=None, controller=None):
    app = Flask(__name__, template_folder="templates")
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("IMPULSE_SECRET_KEY"),
        PASSWORD_HASH=os.environ.get("IMPULSE_PASSWORD_HASH"),
        RESULTS_DIR=RESULTS_DIR,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("IMPULSE_SECURE_COOKIE", "").lower() in ("1", "true"),
        REBOOT_CALLBACK=_reboot_device,
    )
    if config:
        app.config.update(config)
    if not app.config["SECRET_KEY"] or not app.config["PASSWORD_HASH"]:
        raise RuntimeError("Set IMPULSE_SECRET_KEY and IMPULSE_PASSWORD_HASH")
    app.debug = False
    app.jinja_env.autoescape = True
    directory = Path(app.config["RESULTS_DIR"]).resolve()
    if controller is None:
        controller = build_controller(directory)
    app.extensions["recording_controller"] = controller
    socket_ = SocketIO(app, async_mode="threading")

    # Flask-SocketIO keeps the session from connection time. Revocable login
    # tokens also authorize long-lived sockets and streams after a logout.
    logins = set()
    login_attempts = {}
    login_lock = threading.Lock()

    def allow_attempt(address):
        now = time.monotonic()
        with login_lock:
            for key, attempts in list(login_attempts.items()):
                attempts[:] = [attempt for attempt in attempts if now - attempt < 60]
                if not attempts:
                    del login_attempts[key]
            attempts = login_attempts.setdefault(address, [])
            if len(attempts) >= 5:
                return False
            attempts.append(now)
            return True

    def valid_login(token):
        with login_lock:
            return token is not None and token in logins

    def csrf_token():
        if "csrf" not in session:
            session["csrf"] = secrets.token_urlsafe(32)
        return session["csrf"]

    def valid_csrf(token):
        expected = session.get("csrf")
        return isinstance(token, str) and isinstance(expected, str) and hmac.compare_digest(token, expected)

    @app.context_processor
    def inject_csrf():
        return {"csrf_token": csrf_token()}

    @app.before_request
    def authorize():
        if request.endpoint == "static":
            return
        if request.endpoint != "login" and not valid_login(session.get("login")):
            if request.endpoint in ("index", "getFiles", "back_reports", "question_delete"):
                return redirect(url_for("login"))
            abort(401)
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            if not valid_csrf(request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")):
                abort(403)

    @app.after_request
    def prevent_cache(response):
        if request.endpoint != "static":
            response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if valid_login(session.get("login")):
            return redirect(url_for("index"))
        if request.method == "POST":
            address = request.remote_addr
            if not allow_attempt(address):
                return render_template("login.html", error="Слишком много попыток. Повторите через минуту."), 429
            if check_password_hash(app.config["PASSWORD_HASH"], request.form.get("password", "")):
                token = secrets.token_urlsafe(32)
                with login_lock:
                    logins.add(token)
                    login_attempts.pop(address, None)
                session.clear()
                session["login"] = token
                csrf_token()
                return redirect(url_for("index"))
            return render_template("login.html", error="Неверный пароль"), 401
        return render_template("login.html")

    @app.post("/logout")
    def logout():
        with login_lock:
            logins.discard(session.get("login"))
        session.clear()
        return redirect(url_for("login"))

    @app.route("/")
    def index():
        return render_template("index.html")

    @app.route("/update_data")
    def update_data():
        return jsonify(controller.snapshot())

    def authorized_stream(frames):
        token = session.get("login")

        def generate():
            try:
                for frame in frames:
                    if not valid_login(token):
                        break
                    yield frame
            finally:
                if hasattr(frames, "close"):
                    frames.close()
        return generate()

    @app.route("/stream_data")
    @app.route("/stream_data1")
    def stream_data1():
        def snapshots():
            while True:
                yield f"data: {json.dumps(controller.snapshot(), ensure_ascii=False)}\n\n"
                time.sleep(1)

        return Response(authorized_stream(snapshots()), content_type="text/event-stream")

    @app.route("/video_feed_picamera_imp")
    def video_feed_picamera_imp():
        return Response(authorized_stream(controller.frames("imp_cam")),
                        mimetype="multipart/x-mixed-replace; boundary=frame")

    @app.route("/video_feed_picamera_fly")
    def video_feed_picamera_fly():
        return Response(authorized_stream(controller.frames("fly_cam")),
                        mimetype="multipart/x-mixed-replace; boundary=frame")

    def socket_authorized(data):
        return (valid_login(session.get("login")) and isinstance(data, dict)
                and valid_csrf(data.get("csrf")))

    @socket_.on("connect", namespace="/test")
    def socket_connect(auth=None):
        return socket_authorized(auth)

    @socket_.on("connect", namespace="/")
    def default_socket_connect(auth=None):
        return False

    def command(data, action):
        if not socket_authorized(data):
            return {"ok": False, "error": "Требуется авторизация"}
        try:
            action()
            return {"ok": True, "status": controller.snapshot()}
        except ControllerBusy as exc:
            return {"ok": False, "error": str(exc), "status": controller.snapshot()}
        except Exception as exc:
            app.logger.exception("Operator command failed")
            return {"ok": False, "error": str(exc), "status": controller.snapshot()}

    @socket_.on("start1", namespace="/test")
    def start1(data=None):
        return command(data, controller.start)

    @socket_.on("start10", namespace="/test")
    def start10(data=None):
        return command(data, lambda: controller.start(duration=10))

    @socket_.on("stop1", namespace="/test")
    def stop1(data=None):
        return command(data, controller.stop)

    @socket_.on("mode1", namespace="/test")
    def mode1(data=None):
        return command(data, lambda: controller.set_mode(True))

    @socket_.on("mode2", namespace="/test")
    def mode2(data=None):
        return command(data, lambda: controller.set_mode(False))

    @socket_.on("reboot", namespace="/test")
    def socket_reboot(data=None):
        return command(data, lambda: controller.schedule_reboot(app.config["REBOOT_CALLBACK"]))

    @app.errorhandler(ControllerBusy)
    def busy(exc):
        return render_template("busy.html", error=str(exc)), 409

    @app.post("/reboot")
    def reboot():
        controller.schedule_reboot(app.config["REBOOT_CALLBACK"])
        return render_template("reboot.html")

    @app.route("/back_reports")
    def back_reports():
        return redirect(url_for("getFiles"))

    @app.route("/reports/", defaults={"reqPath": ""})
    @app.route("/reports/<path:reqPath>")
    def getFiles(reqPath=""):
        with controller.inactive():
            if reqPath:
                path = _result_path(directory, reqPath)
                if path is None:
                    abort(404)
                try:
                    stream = _open_result(path)
                except FileNotFoundError:
                    abort(404)
                try:
                    return send_file(stream, as_attachment=True, download_name=path.name)
                except Exception:
                    stream.close()
                    raise
            files = []
            for path in _results(directory):
                try:
                    info = path.lstat()
                except FileNotFoundError:
                    continue
                if not stat.S_ISREG(info.st_mode):
                    continue
                files.append({
                    "name": path.name,
                    "mtime": info.st_mtime,
                    "time": datetime.datetime.fromtimestamp(info.st_mtime).strftime("%d-%m-%Y %H:%M:%S"),
                    "size": _readable_size(info.st_size),
                })
            files.sort(key=lambda file: file["mtime"], reverse=True)
        return render_template("files.html.j2", files=files)

    @app.route("/question_delete")
    def question_delete():
        with controller.inactive():
            return render_template("question_delete.html")

    @app.post("/delete_all_files")
    def delete_all_files():
        with controller.inactive():
            for path in _results(directory):
                path.unlink(missing_ok=True)
        return redirect(url_for("getFiles"))

    @app.route("/download_all_files")
    def download_all_files():
        with controller.inactive():
            archive = tempfile.SpooledTemporaryFile(max_size=8 * 1024 * 1024)
            try:
                with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as output:
                    for path in _results(directory):
                        try:
                            source = _open_result(path)
                        except FileNotFoundError:
                            continue
                        with source, output.open(path.name, "w", force_zip64=True) as destination:
                            shutil.copyfileobj(source, destination)
                archive.seek(0)
                return send_file(archive, as_attachment=True, download_name="results.zip",
                                 mimetype="application/zip")
            except Exception:
                archive.close()
                raise

    return app


def main():
    from PWM_generator import start_pwm, stop_pwm
    from zet230_nutrition import close_gpio, zet230_off

    app = create_app()
    controller = app.extensions["recording_controller"]
    socket_ = app.extensions["socketio"]

    def terminate(signum, frame):
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, terminate)
    try:
        zet230_off()
        start_pwm()
        socket_.run(app, host=SERVER_HOST, port=SERVER_PORT, debug=False,
                    use_reloader=False, allow_unsafe_werkzeug=True)
    finally:
        for cleanup in (controller.close, stop_pwm, close_gpio):
            try:
                cleanup()
            except Exception:
                app.logger.exception("Shutdown cleanup failed")


if __name__ == "__main__":
    main()
