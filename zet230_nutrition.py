import threading

from global_variables import GPIO_CHIP, MODE_LINE, ZET_POWER_LINE


_lock = threading.RLock()
_chip = None
_lines = {}


def _set_line(number, value):
    global _chip
    with _lock:
        if number not in _lines:
            import gpiod

            if _chip is None:
                _chip = gpiod.Chip(GPIO_CHIP)
            try:
                line = _chip.get_line(number)
                line.request(consumer="Impulse", type=gpiod.LINE_REQ_DIR_OUT)
            except Exception:
                if not _lines:
                    _chip.close()
                    _chip = None
                raise
            _lines[number] = line
        _lines[number].set_value(value)


def zet230_on():
    _set_line(ZET_POWER_LINE, 1)


def zet230_off():
    _set_line(ZET_POWER_LINE, 0)


def mode_on():
    _set_line(MODE_LINE, 1)


def mode_off():
    _set_line(MODE_LINE, 0)


def close_gpio():
    global _chip
    with _lock:
        errors = []
        for line in _lines.values():
            try:
                line.set_value(0)
            except Exception as exc:
                errors.append(exc)
            try:
                line.release()
            except Exception as exc:
                errors.append(exc)
        _lines.clear()
        if _chip is not None:
            try:
                _chip.close()
            except Exception as exc:
                errors.append(exc)
            finally:
                _chip = None
        if errors:
            raise errors[0]


if __name__ == "__main__":
    from time import sleep

    try:
        mode_on()
        sleep(1)
        mode_off()
    finally:
        close_gpio()
