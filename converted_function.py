"""Преобразование числовых значений протокола ZET230."""

import operator
import struct

import numpy as np


def _read_integer(value, width, signed=False):
    if len(value) != width:
        raise ValueError(f"Expected {width} bytes, got {len(value)}")
    data = bytes(value)
    if len(data) != width:
        raise ValueError(f"Expected {width} bytes, got {len(data)}")
    return int.from_bytes(data, 'little', signed=signed)


def _write_integer(value, width, signed=False):
    number = operator.index(value)
    try:
        return number.to_bytes(width, 'little', signed=signed)
    except OverflowError as exc:
        raise ValueError(f"Integer {number} does not fit in {width} bytes") from exc


def convertBinaryToUint8(value):
    return np.uint8(_read_integer(value, 1))


def convertBinaryToUint16(value):
    return np.uint16(_read_integer(value, 2))


def convertBinaryToUint32(value):
    return np.uint32(_read_integer(value, 4))


def convertBinaryToUint64(value):
    return np.uint64(_read_integer(value, 8))


def convertUint8ToBinary(value):
    return _write_integer(value, 1)


def convertUint16ToBinary(value):
    return _write_integer(value, 2)


def convertUint32ToBinary(value):
    return _write_integer(value, 4)


def convertBinaryToUint(value):
    converters = {
        1: convertBinaryToUint8,
        2: convertBinaryToUint16,
        4: convertBinaryToUint32,
        8: convertBinaryToUint64,
    }
    if len(value) not in converters:
        raise ValueError("Unsigned integer must contain 1, 2, 4 or 8 bytes")
    return converters[len(value)](value)


def convertUintToBinary(value, width=None):
    number = operator.index(value)
    if width is None:
        if isinstance(value, np.integer):
            width = value.dtype.itemsize
        else:
            width = next((size for size in (1, 2, 4, 8)
                          if 0 <= number < 1 << (8 * size)), None)
    if width not in (1, 2, 4, 8):
        raise ValueError("Unsigned integer must fit in 1, 2, 4 or 8 bytes")
    return _write_integer(number, width)


def convertBinaryToInt16(value):
    return _read_integer(value, 2, signed=True)


def convertInt16ToBinary(value):
    return _write_integer(value, 2, signed=True)


def convertBinaryToInt32(value):
    return _read_integer(value, 4, signed=True)


def convertBinaryToString(byte_array):
    return bytes(byte_array).decode('latin-1')


def convertStringToBinary(string):
    return list(string.encode('latin-1'))


def convertBinaryToFloat(value):
    return struct.unpack('<f', bytes(value))[0]


def convertBinaryToFloatArray(value):
    data = bytes(value)
    if len(data) % 4:
        raise ValueError("Float array must contain a multiple of four bytes")
    return [item[0] for item in struct.iter_unpack('<f', data)]
