from datetime import datetime
from typing import BinaryIO


def create_recording(prefix: str, extension: str) -> BinaryIO:
    """Reserve a new output even if the clock repeats a timestamp."""
    stem = f"{prefix}{datetime.now():%d-%m-%Y_%H-%M-%S_%f}"
    suffix = 0
    while True:
        name = f"{stem}_{suffix}" if suffix else stem
        try:
            return open(f"{name}.{extension}", "xb")
        except FileExistsError:
            suffix += 1
