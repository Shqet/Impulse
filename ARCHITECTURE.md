# Architecture

Impulse is a Raspberry Pi acquisition station that coordinates electrical measurements, serial telemetry and two camera streams in a single operator-controlled recording session. It combines a browser interface with hardware adapters and local file storage.

## System overview

```mermaid
flowchart LR
    Browser[Operator browser]
    subgraph Pi[Raspberry Pi]
        Web[Flask and Socket.IO]
        Controller[Recording controller]
        ZET[ZET230 adapter]
        UART[UART adapter]
        Camera[Picamera2 adapters]
        GPIO[GPIO and PWM]
        Files[(Local results directory)]
        Web <-->|Status and commands| Controller
        Controller --> ZET
        Controller --> UART
        Controller --> Camera
        Controller --> GPIO
        ZET -->|DAT| Files
        UART -->|BIN| Files
        Camera -->|H.264| Files
        Camera -->|JPEG previews| Web
        Files -->|Downloads and ZIP| Web
    end
    Browser <-->|HTTP and Socket.IO| Web
    Instrument[ZET230 instrument] <-->|Command, ADC and CAP TCP channels| ZET
    Serial[Serial device] -->|UART| UART
    Sensors[Two cameras] --> Camera
```

| Layer | Implementation |
| --- | --- |
| Operator interface | `server.py`, Jinja templates and Socket.IO command handlers |
| Session ownership | `recording_controller.py`, shared state and cancellation |
| Instrument transport | `ZET230.py`, `command_channel.py`, `ADC_channel.py` |
| Binary protocol | `protocol.py`, `converted_function.py`, `some_help_function.py` |
| Hardware adapters | `uart1.py`, `pi_camera_class.py`, GPIO and PWM modules |
| Configuration | `global_variables.py`, environment overrides |

## Recording lifecycle

The web application owns one recording controller shared across connected operators. The controller serializes lifecycle transitions using a lock and runs the acquisition session in a background worker.

1. A start command reserves a unique session identifier and enters `STARTING`.
2. The worker connects the ZET230, starts ADC acquisition, opens UART recording and starts each available camera. Each device is registered for cleanup before its startup attempt.
3. The session enters `RECORDING` once startup succeeds. The controller monitors active devices and uses a monotonic deadline for timed recordings. The browser offers manual and ten-second recording modes.
4. A stop request, expired deadline or device error moves the controller to `STOPPING`. Device cleanup runs concurrently under a shared time budget, including ADC draining and transport closure.
5. Successful cleanup returns the controller to `IDLE`. Failures expose an `ERROR` state. Unfinished cleanup blocks another recording and can be retried once the previous cleanup jobs have finished.

Cancellation also applies during startup. Missing cameras are tolerated, while ZET230 and UART must start successfully. Active device failures terminate the session and initiate cleanup of the remaining participants.

## Data and transport

| Stream | File format | Handling |
| --- | --- | --- |
| ZET230 ADC | `.DAT` | 512-byte metadata header followed by complete 1024-byte nonzero ADC blocks |
| UART | `.bin` | Raw serial bytes, default baud rate 1,000,000 |
| Both cameras | `.h264` | Separate encoded video files, default requested configuration 800 × 600 at 60 fps |

File names carry a common session identifier prefix and individual timestamps. The file browser supports downloads, archive creation and deletion while acquisition is inactive. Results remain on local storage.

ZET230 uses three TCP connections for commands, ADC and CAP. Command exchanges assemble fixed-width 1024-byte messages, validate reply identity and command codes, and verify echoed configuration values. The ADC reader reassembles fragmented TCP receives and keeps complete blocks even when a partial block is interrupted. Eleven consecutive all-zero blocks end the stream according to the historical protocol convention. A legacy conversion utility in `test.py` strips 64 auxiliary bytes from each ADC block while preserving the DAT header.

## Engineering considerations

- **Partial failure and concurrent access.** Startup rollback, bounded cleanup, cancellable I/O and a single shared session guard protect device ownership across browser clients.
- **Binary compatibility.** Explicit field offsets and widths preserve signed values, endianness and previously unspecified protocol fields when commands are updated. Recording and legacy conversion preserve the existing DAT layout.
- **Video acquisition.** Picamera2 handles H.264 encoding, while OpenCV creates JPEG previews and elapsed-time overlays. Each camera caches preview frames and exposes its availability and recording status. A static fallback image supports an unavailable preview.
- **Operator access.** Password-hash authentication, session keys, CSRF checks, login throttling and validated result paths protect the web interface. HTTP deployment is intended for a controlled network, with HTTPS available through a reverse proxy.

The session identifier groups related outputs. Device starts occur sequentially and camera overlays use their own elapsed-time origins. Hardware-level synchronization, precise cross-stream alignment and sustained throughput require measurement on the actual acquisition bench.

## Verification

The automated suite exercises protocol encoding and round-trips, fragmented TCP data, command validation, truncated ADC streams, connection cancellation, lifecycle rollback, bounded shutdown, multi-client guards, authentication and result handling. Integration tests drive the operator workflow through the actual Python adapters with substituted hardware interfaces.

The project owner confirmed operation on the physical setup. The [bench checklist](README.ru.md#проверки-на-стенде) covers device replies, legacy DAT compatibility, timed recordings, disconnect recovery and both video channels when changing equipment or firmware.
