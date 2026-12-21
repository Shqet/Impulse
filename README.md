# Impulse

[![Tests](https://github.com/Shqet/Impulse/actions/workflows/tests.yml/badge.svg?branch=master)](https://github.com/Shqet/Impulse/actions/workflows/tests.yml)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB)](requirements.txt)
[![Latest release](https://img.shields.io/github/v/release/Shqet/Impulse)](https://github.com/Shqet/Impulse/releases/latest)

**Impulse turns a Raspberry Pi into a browser-controlled recording station.** One operator can capture electrical measurements from a ZET230, raw UART telemetry and H.264 video from two cameras in one session. Each file carries a shared session ID so the operator can match the recordings later.

[Architecture and data flow](ARCHITECTURE.md) · [AI-assisted development](AI_WORKFLOW.md) · [Русское руководство](README.ru.md)

## Operator walkthrough

The console supports manual and ten-second recordings. During startup, the operator can cancel the connection. While recording, the console shows each camera and the status of the instrument and serial port. Once the writers finish, the operator can download individual files or a ZIP archive.

[![Russian-language operator console cycling through startup, recording, shutdown and idle with two test patterns](docs/session.gif)](docs/console.png)

*Browser capture with simulated devices and camera test patterns. Click the animation for a still image. The project owner also confirmed operation on the physical setup.*

<details>
<summary>View the results browser with sample files</summary>

![Download page with a DAT file, a UART binary and two camera recordings](docs/results.png)

</details>

## Engineering challenges and solutions

I built the original recording system in 2024. In 2026 I used Codex to audit and modernize it, then checked the result on the equipment. The [engineering workflow](AI_WORKFLOW.md) traces the work from parallel code reviews to regression tests and hardware acceptance.

| Failure mode | Implementation and evidence |
| --- | --- |
| A single 1,024-byte ADC block could arrive in two 512-byte reads and disappear from the recording. | The [ADC reader](ADC_channel.py) accumulates fragments and writes complete blocks. [Protocol tests](tests/test_protocol.py) cover fragmentation, partial EOF and device replies. |
| A second browser could start a competing recording, or an old timer could stop a new session. | One [controller](recording_controller.py) owns the devices and the timer. [Lifecycle tests](tests/test_controller.py) exercise cancellation, overlap, rollback and retry. |
| A disk error during the final UART flush could leave the operator seeing a successful stop. | The controller checks device errors after the writers finish. [The regression test](tests/test_controller.py) injects the error during shutdown. |
| Long camera recordings could exceed the ZIP member size limit. | The [archive endpoint](server.py) streams files with ZIP64 enabled. [Web tests](tests/test_web.py) lower the size threshold to exercise this path quickly. |

## Run the tests without hardware

Use Python 3.10 or later. GitHub Actions runs the suite on Ubuntu and Windows with Python 3.10 and 3.12.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

On Windows, activate the environment with `.\.venv\Scripts\Activate.ps1`. The [integration test](tests/test_integration.py) logs in, starts and stops a session over Socket.IO, checks recorded bytes and downloads the DAT file. It substitutes the physical interfaces so the Python adapters run on a development machine.

## Deploy on Raspberry Pi

Install the OS packages for Picamera2, libcamera, OpenCV and the libgpiod 1.x Python bindings (`Chip.get_line`). The process needs access to GPIO, UART, the cameras and the ZET230 network. The ZET230 and UART are required for recording. Cameras are optional.

```bash
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export IMPULSE_PASSWORD_HASH="$(python -c 'from getpass import getpass; from werkzeug.security import generate_password_hash; print(generate_password_hash(getpass("Operator password: ")))')"
export IMPULSE_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
python server.py
```

Open `http://<pi-address>:8080` on the controlled local network. The commands above set credentials for the current shell. For HTTPS behind a reverse proxy, set `IMPULSE_SECURE_COOKIE=1`. Run a single server process to keep hardware ownership in one controller.

| Setting | Default |
| --- | --- |
| ZET230 host and command / ADC / CAP ports | `10.43.0.181` · `1808` / `1809` / `1810` |
| UART | `/dev/ttyAMA2` at 1,000,000 baud |
| GPIO chip and power / mode / PWM lines | `gpiochip4` · `4` / `17` / `12` |
| Camera indices and requested capture settings | `0`, `1` · 800 × 600 at 60 fps |
| Output directory | `results/` beside the application |

See [runtime settings](global_variables.py) for environment variables and [architecture](ARCHITECTURE.md) for the binary layout and timing constraints. When changing hardware or firmware, check command replies, DAT compatibility, both camera streams and recovery after a disconnect.
