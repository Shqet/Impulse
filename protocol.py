"""Fixed-width ZET230 packets and DAT headers."""

from converted_function import (
    convertBinaryToUint, convertBinaryToString, convertBinaryToFloatArray,
    convertUintToBinary, convertInt16ToBinary, convertBinaryToInt16,
)

WIRE_SIZE = 1024
DAT_HEADER_SIZE = 512

protocol_offsets = {
    'Command': 0,
    'StartADC': 4,
    'StartDAC': 6,
    'Restart': 8,
    'QuantityChannelADC': 14,
    'QuantityChannelDAC': 16,
    'TypeDataADC': 18,
    'TypeDataDAC': 19,
    'ChannelADC': 20,
    'ChannelDAC': 24,
    'ICPChannel': 28,
    'WorkChADC': 36,
    'WorkChDAC': 38,
    'CodAmplify': 40,
    'ModaADC': 186,
    'RateADC': 188,
    'RateDAC': 190,
    'UsefulDataADC': 192,
    'DigitalInput': 216,
    'DigitalOutput': 220,
    'VersionDSP': 236,
    'DeviceName': 268,
    'SerialNumber': 300,
    'DigitalOutEnable': 316,
    'DigitalResolutionADC': 336,
    'DigitalResolutionDAC': 464,
}

protocol_size = {
    'Command': 2,
    'StartADC': 2,
    'StartDAC': 2,
    'Restart': 2,
    'QuantityChannelADC': 2,
    'QuantityChannelDAC': 2,
    'TypeDataADC': 1,
    'TypeDataDAC': 1,
    'ChannelADC': 4,
    'ChannelDAC': 4,
    'ICPChannel': 4,
    'WorkChADC': 2,
    'WorkChDAC': 2,
    'CodAmplify': 2,
    'ModaADC': 2,
    'RateADC': 2,
    'RateDAC': 2,
    'UsefulDataADC': 2,
    'DigitalInput': 4,
    'DigitalOutput': 4,
    'VersionDSP': 32,
    'DeviceName': 16,
    'SerialNumber': 4,
    'DigitalOutEnable': 4,
    'DigitalResolutionADC': 16,
    'DigitalResolutionDAC': 16,
}

_WRITABLE_FIELDS = (
    'Command',
    'StartADC',
    'StartDAC',
    'Restart',
    'ChannelADC',
    'ChannelDAC',
    'ICPChannel',
    'WorkChADC',
    'WorkChDAC',
    'CodAmplify',
    'ModaADC',
    'RateADC',
    'RateDAC',
    'UsefulDataADC',
    'DigitalOutput',
    'DigitalOutEnable',
)
_SIGNED_FIELDS = ('StartADC', 'StartDAC')
_STRING_FIELDS = ('VersionDSP', 'DeviceName')
_FLOAT_FIELDS = ('DigitalResolutionADC', 'DigitalResolutionDAC')


def _packet_bytes(byte_str):
    if len(byte_str) not in (DAT_HEADER_SIZE, WIRE_SIZE):
        raise ValueError(f"ZET230 packet must contain 512 or 1024 bytes, got {len(byte_str)}")
    data = bytes(byte_str)
    if len(data) not in (DAT_HEADER_SIZE, WIRE_SIZE):
        raise ValueError(f"ZET230 packet must contain 512 or 1024 bytes, got {len(data)}")
    return data


class zet230_protocol:
    def __init__(self, byte_str=None):
        self.update(bytes(WIRE_SIZE) if byte_str is None else byte_str)

    def update(self, byte_str):
        data = _packet_bytes(byte_str)
        self.BinaryCommand = data.ljust(WIRE_SIZE, b'\x00')
        for field in protocol_offsets:
            self._get_field(field, data)

    def _get_field(self, field, byte_str):
        data = _packet_bytes(byte_str)
        offset = protocol_offsets[field]
        value = data[offset:offset + protocol_size[field]]
        if field in _SIGNED_FIELDS:
            value = convertBinaryToInt16(value)
        elif field in _STRING_FIELDS:
            value = convertBinaryToString(value)
        elif field in _FLOAT_FIELDS:
            value = convertBinaryToFloatArray(value)
        else:
            value = convertBinaryToUint(value)
        setattr(self, field, value)
        return value

    def _encode_field(self, field, value):
        if field in _SIGNED_FIELDS:
            return convertInt16ToBinary(value)
        return convertUintToBinary(value, protocol_size[field])

    def _set_field(self, field, value):
        self._encode_field(field, value)
        setattr(self, field, value)

    def _write_field(self, field, binary_string):
        _packet_bytes(binary_string)
        offset = protocol_offsets[field]
        size = protocol_size[field]
        binary_string[offset:offset + size] = self._encode_field(field, getattr(self, field))
        return binary_string

    def convertSelfToBinaryString(self):
        result = bytearray(_packet_bytes(self.BinaryCommand).ljust(WIRE_SIZE, b'\x00'))
        for field in _WRITABLE_FIELDS:
            self._write_field(field, result)
        return bytes(result)

    def convertSelfToBinary512String(self):
        return self.convertSelfToBinaryString()[:DAT_HEADER_SIZE]

    def getCommand(self, byte_str):
        return self._get_field('Command', byte_str)

    def getStartADC(self, byte_str):
        return self._get_field('StartADC', byte_str)

    def getStartDAC(self, byte_str):
        return self._get_field('StartDAC', byte_str)

    def getRestart(self, byte_str):
        return self._get_field('Restart', byte_str)

    def getQuantityChannelADC(self, byte_str):
        return self._get_field('QuantityChannelADC', byte_str)

    def getQuantityChannelDAC(self, byte_str):
        return self._get_field('QuantityChannelDAC', byte_str)

    def getTypeDataADC(self, byte_str):
        return self._get_field('TypeDataADC', byte_str)

    def getTypeDataDAC(self, byte_str):
        return self._get_field('TypeDataDAC', byte_str)

    def getChannelADC(self, byte_str):
        return self._get_field('ChannelADC', byte_str)

    def getChannelDAC(self, byte_str):
        return self._get_field('ChannelDAC', byte_str)

    def getICPChannel(self, byte_str):
        return self._get_field('ICPChannel', byte_str)

    def getWorkChADC(self, byte_str):
        return self._get_field('WorkChADC', byte_str)

    def getWorkChDAC(self, byte_str):
        return self._get_field('WorkChDAC', byte_str)

    def getCodAmplify(self, byte_str):
        return self._get_field('CodAmplify', byte_str)

    def getModaADC(self, byte_str):
        return self._get_field('ModaADC', byte_str)

    def getRateADC(self, byte_str):
        return self._get_field('RateADC', byte_str)

    def getRateDAC(self, byte_str):
        return self._get_field('RateDAC', byte_str)

    def getUsefulDataADC(self, byte_str):
        return self._get_field('UsefulDataADC', byte_str)

    def getDigitalInput(self, byte_str):
        return self._get_field('DigitalInput', byte_str)

    def getDigitalOutput(self, byte_str):
        return self._get_field('DigitalOutput', byte_str)

    def getVersionDSP(self, byte_str):
        return self._get_field('VersionDSP', byte_str)

    def getDeviceName(self, byte_str):
        return self._get_field('DeviceName', byte_str)

    def getSerialNumber(self, byte_str):
        return self._get_field('SerialNumber', byte_str)

    def getDigitalOutEnable(self, byte_str):
        return self._get_field('DigitalOutEnable', byte_str)

    def getDigitalResolutionADC(self, byte_str):
        return self._get_field('DigitalResolutionADC', byte_str)

    def getDigitalResolutionDAC(self, byte_str):
        return self._get_field('DigitalResolutionDAC', byte_str)

    def setCommand(self, command):
        self._set_field('Command', command)

    def setToBinaryCommand(self, binary_string):
        return self._write_field('Command', binary_string)

    def setStartADC(self, startADC):
        self._set_field('StartADC', startADC)

    def setToBinaryStartADC(self, binary_string):
        return self._write_field('StartADC', binary_string)

    def setStartDAC(self, startDAC):
        self._set_field('StartDAC', startDAC)

    def setToBinaryStartDAC(self, binary_string):
        return self._write_field('StartDAC', binary_string)

    def setRestart(self, Restart):
        self._set_field('Restart', Restart)

    def setToBinaryRestart(self, binary_string):
        return self._write_field('Restart', binary_string)

    def setChannelADC(self, channelADC):
        self._set_field('ChannelADC', channelADC)

    def setToBinaryChannelADC(self, binary_string):
        return self._write_field('ChannelADC', binary_string)

    def setChannelDAC(self, channelDAC):
        self._set_field('ChannelDAC', channelDAC)

    def setToBinaryChannelDAC(self, binary_string):
        return self._write_field('ChannelDAC', binary_string)

    def setICPChannel(self, ICPChannel):
        self._set_field('ICPChannel', ICPChannel)

    def setToBinaryICPChannel(self, binary_string):
        return self._write_field('ICPChannel', binary_string)

    def setWorkChADC(self, workChADC):
        self._set_field('WorkChADC', workChADC)

    def setToBinaryWorkChADC(self, binary_string):
        return self._write_field('WorkChADC', binary_string)

    def setWorkChDAC(self, workChDAC):
        self._set_field('WorkChDAC', workChDAC)

    def setToBinaryWorkChDAC(self, binary_string):
        return self._write_field('WorkChDAC', binary_string)

    def setCodAmplify(self, codAmplify):
        self._set_field('CodAmplify', codAmplify)

    def setToBinaryCodAmplify(self, binary_string):
        return self._write_field('CodAmplify', binary_string)

    def setModaADC(self, modaADC):
        self._set_field('ModaADC', modaADC)

    def setToBinaryModaADC(self, binary_string):
        return self._write_field('ModaADC', binary_string)

    def setRateADC(self, rateADC):
        self._set_field('RateADC', rateADC)

    def setToBinaryRateADC(self, binary_string):
        return self._write_field('RateADC', binary_string)

    def setRateDAC(self, rateDAC):
        self._set_field('RateDAC', rateDAC)

    def setToBinaryRateDAC(self, binary_string):
        return self._write_field('RateDAC', binary_string)

    def setUsefulDataADC(self, usefulDataADC):
        self._set_field('UsefulDataADC', usefulDataADC)

    def setToBinaryUsefulDataADC(self, binary_string):
        return self._write_field('UsefulDataADC', binary_string)

    def setDigitalOutput(self, digitalOutput):
        self._set_field('DigitalOutput', digitalOutput)

    def setToBinaryDigitalOutput(self, binary_string):
        return self._write_field('DigitalOutput', binary_string)

    def setDigitalOutEnable(self, digitalOutEnable):
        self._set_field('DigitalOutEnable', digitalOutEnable)

    def setToBinaryDigitalOutEnable(self, binary_string):
        return self._write_field('DigitalOutEnable', binary_string)

    def print_all(self):
        for field in protocol_offsets:
            print(f'{field}: {getattr(self, field)}')
