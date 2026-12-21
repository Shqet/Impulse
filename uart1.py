import datetime
import threading

from global_variables import UART_BAUDRATE, UART_PORT
from statuses import setStatus


class uart1:
    def __init__(self, port=UART_PORT):
        self.port = port
        self.ser = None
        self.last_error = None
        self._stop = threading.Event()
        self._thread = None
        self._lock = threading.RLock()

    @property
    def is_recording(self):
        return self._thread is not None and self._thread.is_alive()

    @property
    def read(self):
        return self.is_recording

    @property
    def flag(self):
        return self.ser is not None

    def port_open(self, port):
        import serial

        return serial.Serial(
            port=port,
            baudrate=UART_BAUDRATE,
            stopbits=serial.STOPBITS_ONE,
            bytesize=serial.EIGHTBITS,
            timeout=1,
        )

    def port_refresh(self):
        with self._lock:
            self.stop_read()
            self.ser = self.port_open(self.port)
            setStatus("connectToUART", "True")

    def start_read(self, filename="uart"):
        with self._lock:
            if self.is_recording:
                return
            self.last_error = None
            output = None
            try:
                if self.ser is not None:
                    self.ser.close()
                self.ser = self.port_open(self.port)
                setStatus("connectToUART", "True")
                self.ser.flush()
                self.ser.reset_input_buffer()
                timestamp = datetime.datetime.now().strftime("%d-%m-%Y_%H-%M-%S_%f")
                output = open(f"{filename}{timestamp}.bin", "xb")
                self._stop.clear()
                self._thread = threading.Thread(
                    target=self._read, args=(self.ser, output), daemon=True
                )
                setStatus("writeFromUART", "True")
                self._thread.start()
            except Exception as exc:
                self.last_error = str(exc)
                if output is not None:
                    output.close()
                self._close_port()
                setStatus("writeFromUART", "False")
                raise

    def _close_port(self):
        try:
            if self.ser is not None:
                self.ser.close()
        finally:
            self.ser = None
            setStatus("connectToUART", "False")

    def _read(self, port, output):
        try:
            with output:
                while not self._stop.is_set():
                    try:
                        data = port.read(1)
                    except Exception:
                        if self._stop.is_set():
                            break
                        raise
                    if data:
                        output.write(data)
        except Exception as exc:
            self.last_error = str(exc)
        finally:
            try:
                self._close_port()
            except Exception as exc:
                self.last_error = str(exc)
            setStatus("writeFromUART", "False")

    def stop_read(self):
        with self._lock:
            self._stop.set()
            if self.is_recording:
                self._thread.join(timeout=2)
                if self._thread.is_alive():
                    self._close_port()
                    self._thread.join(timeout=1)
                if self._thread.is_alive():
                    self.last_error = "UART reader did not stop"
                    raise TimeoutError(self.last_error)
            else:
                self._close_port()
            self._thread = None
            setStatus("writeFromUART", "False")

    def close(self):
        self.stop_read()


if __name__ == "__main__":
    import time

    uart = uart1()
    try:
        uart.start_read("1")
        time.sleep(5)
    finally:
        uart.close()
