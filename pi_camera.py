"""Legacy procedural camera interface. Initialize only when used."""

from pi_camera_class import Picamera

_camera = None


def _get_camera():
    global _camera
    if _camera is None:
        _camera = Picamera()
    return _camera


def get_camera_frame():
    return _get_camera().get_camera_frame()


def generate_frames():
    yield from _get_camera().generate_frames()


def pi_camera_start(path):
    _get_camera().pi_camera_start(path)


def pi_camera_stop():
    if _camera is not None:
        _camera.pi_camera_stop()


def close():
    global _camera
    if _camera is not None:
        try:
            _camera.close()
        finally:
            _camera = None
