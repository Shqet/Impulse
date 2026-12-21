import logging
import threading

from global_variables import GPIO_CHIP, PWM_LINE


_lock = threading.Lock()
_stop = threading.Event()
_thread = None
last_error = None


def start_pwm():
    global _thread, last_error
    with _lock:
        if _thread is not None and _thread.is_alive():
            return
        last_error = None
        chip = None
        line = None
        requested = False
        try:
            import gpiod

            chip = gpiod.Chip(GPIO_CHIP)
            line = chip.get_line(PWM_LINE)
            line.request(consumer="Impulse PWM", type=gpiod.LINE_REQ_DIR_OUT)
            requested = True
            _stop.clear()
            _thread = threading.Thread(target=pwm, args=(chip, line), daemon=True)
            _thread.start()
        except Exception as exc:
            last_error = str(exc)
            try:
                if requested:
                    line.release()
            finally:
                if chip is not None:
                    chip.close()
            raise


def pwm(chip, line):
    global last_error
    try:
        while not _stop.is_set():
            line.set_value(1)
            if _stop.wait(0.097):
                break
            line.set_value(0)
            _stop.wait(0.003)
    except Exception as exc:
        last_error = str(exc)
        logging.exception("PWM operation failed")
    finally:
        for cleanup in (lambda: line.set_value(0), line.release, chip.close):
            try:
                cleanup()
            except Exception as exc:
                last_error = str(exc)
                logging.exception("PWM cleanup failed")


def stop_pwm():
    global _thread, last_error
    with _lock:
        _stop.set()
        if _thread is not None:
            _thread.join(timeout=2)
            if _thread.is_alive():
                last_error = "PWM thread did not stop"
                raise TimeoutError(last_error)
            _thread = None
            if last_error is not None:
                raise RuntimeError(last_error)
