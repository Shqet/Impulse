"""Runtime settings for the original Raspberry Pi installation."""

import os
from pathlib import Path


def _integer(name, default, minimum, maximum):
    value = int(os.environ.get(name, default))
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum}")
    return value


zet230IP = os.environ.get("IMPULSE_ZET_HOST", "10.43.0.181")
commandPort = _integer("IMPULSE_COMMAND_PORT", 1808, 1, 65535)
ADC_Port = _integer("IMPULSE_ADC_PORT", 1809, 1, 65535)
CAP_Port = _integer("IMPULSE_CAP_PORT", 1810, 1, 65535)

UART_PORT = os.environ.get("IMPULSE_UART_PORT", "/dev/ttyAMA2")
UART_BAUDRATE = _integer("IMPULSE_UART_BAUDRATE", 1000000, 1, 4000000)
GPIO_CHIP = os.environ.get("IMPULSE_GPIO_CHIP", "gpiochip4")
ZET_POWER_LINE = _integer("IMPULSE_POWER_LINE", 4, 0, 255)
MODE_LINE = _integer("IMPULSE_MODE_LINE", 17, 0, 255)
PWM_LINE = _integer("IMPULSE_PWM_LINE", 12, 0, 255)

CAMERA_NUMBERS = (
    _integer("IMPULSE_CAMERA_IMP", 0, 0, 255),
    _integer("IMPULSE_CAMERA_FLY", 1, 0, 255),
)
CAMERA_WIDTH = _integer("IMPULSE_CAMERA_WIDTH", 800, 1, 8192)
CAMERA_HEIGHT = _integer("IMPULSE_CAMERA_HEIGHT", 600, 1, 8192)
CAMERA_FRAME_RATE = _integer("IMPULSE_CAMERA_FPS", 60, 1, 240)

RESULTS_DIR = Path(
    os.environ.get("IMPULSE_RESULTS_DIR", Path(__file__).resolve().parent / "results")
).expanduser().resolve()
SERVER_HOST = os.environ.get("IMPULSE_HOST", "0.0.0.0")
SERVER_PORT = _integer("IMPULSE_PORT", 8080, 1, 65535)
