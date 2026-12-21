# AI-assisted engineering workflow

Impulse was originally developed by its owner in 2024 as a Raspberry Pi measurement and recording system. In December 2026, the owner used OpenAI Codex to modernize the existing codebase while preserving its hardware configuration and recording formats. The owner directed the work and confirmed operation on the physical hardware after the changes.

## Parallel work and integration

The modernization began with three scoped analyses of the protocol, hardware adapters, and operator web application. The coordinator used their findings to define implementation tasks and assign separate file ownership for parallel development.

| Workstream | Implementation | Evidence |
| --- | --- | --- |
| ZET230 protocol | Correct command handling and ADC stream framing while preserving the historical DAT format. | [`protocol.py`](protocol.py), [`ADC_channel.py`](ADC_channel.py), [`tests/test_protocol.py`](tests/test_protocol.py), commit `4082fda` |
| Hardware adapters | Manage UART, camera, and GPIO lifecycles, recording files, and resource cleanup. | [`uart1.py`](uart1.py), [`pi_camera_class.py`](pi_camera_class.py), [`tests/test_hardware.py`](tests/test_hardware.py), commit `6dc820a` |
| Web and recording control | Serialize recording sessions, enforce operator authentication, and protect file operations. | [`recording_controller.py`](recording_controller.py), [`server.py`](server.py), [`tests/test_web.py`](tests/test_web.py), commit `4e321c2` |

The coordinator integrated the workstreams, checked their shared interfaces, and verified the operator recording flow with [integration tests](tests/test_integration.py). Repository history records the work in scoped commits with Codex co-authorship. The repository's [agent instructions](Agents.md) define task ownership, review, and commit responsibilities.

## Independent review

A separate review identified additional failure cases during integration. Their fixes have corresponding regression tests.

- A UART flush error during recording shutdown could be lost. The controller now reports the error and ends the session. See [`test_recording_error_during_stop_is_reported`](tests/test_controller.py).
- Streaming large recording files into a ZIP archive requires ZIP64 support. The archive writer now enables it explicitly, and [`test_results_only_and_zip`](tests/test_web.py) exercises this path with a reduced ZIP64 size threshold.
- A failure to launch a recording worker could block subsequent recording attempts. [`test_failed_worker_launch_can_be_retried`](tests/test_controller.py) verifies that the controller recovers and accepts a retry, including a failure to launch the stop worker.

## Verification and acceptance

The automated suite covers protocol framing, hardware adapter lifecycles, recording state transitions, configuration, DAT conversion, and HTTP and Socket.IO behavior. Hardware dependencies are substituted in local tests so that the suite can run without a Raspberry Pi or ZET230.

```bash
python -m pytest -q
```

The [deployment guide](README.md#deploy-on-raspberry-pi) covers installation. The [bench checklist](README.ru.md#проверки-на-стенде) describes checks to repeat when changing the hardware or firmware.
