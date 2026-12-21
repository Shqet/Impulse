import os
from pathlib import Path
import subprocess
import sys


def run_config(code, **settings):
    env = {key: value for key, value in os.environ.items() if not key.startswith("IMPULSE_")}
    env.update(settings)
    return subprocess.run(
        [sys.executable, "-B", "-c", code],
        cwd=Path(__file__).resolve().parents[1],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_original_defaults():
    result = run_config(
        "import global_variables as c; "
        "assert (c.zet230IP, c.commandPort, c.ADC_Port, c.CAP_Port) == "
        "('10.43.0.181', 1808, 1809, 1810); "
        "assert (c.UART_PORT, c.UART_BAUDRATE) == ('/dev/ttyAMA2', 1000000); "
        "assert (c.GPIO_CHIP, c.ZET_POWER_LINE, c.MODE_LINE, c.PWM_LINE) == ('gpiochip4', 4, 17, 12); "
        "assert (c.CAMERA_NUMBERS, c.CAMERA_WIDTH, c.CAMERA_HEIGHT, c.CAMERA_FRAME_RATE) == ((0, 1), 800, 600, 60); "
        "assert (c.SERVER_HOST, c.SERVER_PORT) == ('0.0.0.0', 8080)"
    )
    assert result.returncode == 0, result.stderr


def test_environment_overrides(tmp_path):
    result = run_config(
        "import global_variables as c; "
        "assert c.commandPort == 1234; assert c.UART_PORT == 'COM1'; "
        "assert c.RESULTS_DIR.is_absolute(); print(c.RESULTS_DIR.name)",
        IMPULSE_COMMAND_PORT="1234",
        IMPULSE_UART_PORT="COM1",
        IMPULSE_RESULTS_DIR=str(tmp_path / "capture"),
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "capture"


def test_invalid_port_fails_early():
    result = run_config("import global_variables", IMPULSE_COMMAND_PORT="70000")
    assert result.returncode != 0
    assert "IMPULSE_COMMAND_PORT" in result.stderr
