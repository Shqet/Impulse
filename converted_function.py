"""
Содержит необходимые функции конвертации числовых типов данных в бинарный и обратно
"""


import math
import struct
import numpy as np

def convertBinaryToUint16(value:list[2]):
    return np.uint16(value[0] + (value[1] << 8))

def convertUint16ToBinary(value:np.uint16):
    return struct.pack('<H', value)

def convertBinaryToUint32(value:list[4]):
    return np.uint32(value[0] + (value[1] << 8)+(value[2] << 16)+(value[3] << 24))

def convertBinaryToUint64(value:list[8]):
    return np.uint64(value[0] + (value[1] << 8)+(value[2] << 16)+(value[3] << 24)+(value[4] << 32)+(value[5] << 40)+(value[6] << 48)+(value[7] << 56))

def convertUint32ToBinary(value:np.uint32):
    return struct.pack('<I', value)

def convertBinaryToUint8(value:list[1]):
    return np.uint8(value[0])

def convertUint8ToBinary(value:np.uint8):
    return struct.pack('<H', value)

def convertBinaryToUint(value:list):
    if len(value) == 1:
        return convertBinaryToUint8(value)
    elif len(value) == 2:
        return convertBinaryToUint16(value)
    elif len(value) == 4:
        return convertBinaryToUint32(value)
    return -555

def convertUintToBinary(value):
    if type(value) == np.uint8:
        return convertUint8ToBinary(value)
    elif type(value) == np.uint16:
        return convertUint16ToBinary(value)
    elif type(value) == np.uint32:
        return convertUint32ToBinary(value)
    return b'-555'

def convertBinaryToInt16(value:list[2]):
    # tmp = np.int16(value, 'little')
    value = bytes([value[0], value[1]])
    return struct.unpack('<h', value)[0]

def convertInt16ToBinary(value:np.int16):
    try:
        return struct.pack('<h', value)
    except:
        print("Error with convertInt16ToBinary")
        return struct.pack('<h', 0)
    # return bytes([value & 0xff, (value >> 8) & 0xff])

def convertBinaryToInt32(value:list[4]):
    tmp = bytearray(value)
    return struct.unpack('<l', tmp)[0]

def convertBinaryToString(byte_array):
    string = []
    for i in range(len(byte_array)):
        string.append(chr(byte_array[i]))
    return ''.join(string)

def convertStringToBinary(string):
    byte_array = []
    for i in range(len(string)):
        byte_array.append(ord(string[i]))
    return byte_array

def convertBinaryToFloat(value):
    hexbytes = b''.join([value[0].to_bytes(1, 'little'), value[1].to_bytes(1, 'little'), value[2].to_bytes(1, 'little'), value[3].to_bytes(1, 'little')])


    return struct.unpack('>f', hexbytes)



def convertBinaryToFloatArray(value:list):
    arr = []

    for i in range(0, len(value), 4):
        tmp = []
        for j in range(0, 4):
            tmp.append(value[i+3-j])
        arr.append(convertBinaryToFloat(tmp))
    return arr

