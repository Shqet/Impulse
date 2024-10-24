"""
Описывает базовоае взаимодействие с протоколом компонента ZET230
"""


import dataclasses
import numpy as np
from numpy import char

from enum import Enum

from converted_function import convertBinaryToUint, convertBinaryToString, \
    convertBinaryToFloatArray, convertUintToBinary, convertInt16ToBinary, convertUint16ToBinary, convertBinaryToInt16

#Отступы на которых соответствущие поля расположены в 1024 байтной строке байт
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
    'UsefulDataADC':192,
    'DigitalInput': 216,
    'DigitalOutput': 220,
    'VersionDSP': 236,
    'DeviceName': 268,
    'SerialNumber': 300,
    'DigitalOutEnable': 316,
    'DigitalResolutionADC': 336,
    'DigitalResolutionDAC': 464,
}
#Размеры соответсвующих полей в байтах
protocol_size={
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
    'UsefulDataADC':2,
    'DigitalInput': 4,
    'DigitalOutput': 4,
    'VersionDSP': 32,
    'DeviceName': 16,
    'SerialNumber': 4,
    'DigitalOutEnable': 4,
    'DigitalResolutionADC': 4*4,
    'DigitalResolutionDAC': 4*4,
}






class zet230_protocol:
    """
    Предназначен для хранения и редактирования исформации получаемой с компонента ZET230 командой GetInfo()
    """
    Command: np.uint16
    StartADC: np.int16
    StartDAC: np.int16
    Restart: np.uint16
    QuantityChannelADC: np.uint16
    QuantityChannelDAC: np.uint16
    TypeDataADC: np.uint8
    TypeDataDAC: np.uint8
    ChannelADC: np.uint32
    ChannelDAC: np.uint32
    ICPChannel: np.uint32
    WorkChADC: np.uint16
    WorkChDAC: np.uint16
    CodAmplify: np.uint16
    ModaADC: np.uint16
    RateADC: np.uint16
    RateDAC: np.uint16
    UsefulDataADC: np.uint16
    DigitalInput: np.uint32
    DigitalOutput: np.uint32
    VersionDSP: [char]
    DeviceName: [char]
    SerialNumber: np.uint32
    DigitalOutEnable: np.uint32
    DigitalResolutionADC: [float]
    DigitalResolutionDAC: [float]
    BinaryCommand: bytes

    def __init__(self, byte_str: bytes = None):
        if byte_str is not None:
            self.update(byte_str)
        else:
            self.update(bytes([0]*1024))

    def update(self, byte_str:bytes):
        self.BinaryCommand = byte_str
        self.getCommand(byte_str)
        self.getStartADC(byte_str)
        self.getStartDAC(byte_str)

        self.Restart = np.int16(0)

        self.getQuantityChannelADC(byte_str)
        self.getQuantityChannelDAC(byte_str)
        self.getTypeDataADC(byte_str)
        self.getTypeDataDAC(byte_str)
        self.getChannelADC(byte_str)
        self.getChannelDAC(byte_str)
        self.getICPChannel(byte_str)
        self.getWorkChADC(byte_str)
        self.getWorkChDAC(byte_str)
        self.getCodAmplify(byte_str)
        self.getModaADC(byte_str)
        self.getRateADC(byte_str)
        self.getRateDAC(byte_str)
        self.getUsefulDataADC(byte_str)
        self.getDigitalInput(byte_str)
        self.getDigitalOutput(byte_str)
        self.getVersionDSP(byte_str)
        self.getDeviceName(byte_str)
        self.getSerialNumber(byte_str)
        self.getDigitalOutEnable(byte_str)
        self.getDigitalResolutionADC(byte_str)
        self.getDigitalResolutionDAC(byte_str)

    def getCommand(self, byte_str):
        byte_array = []
        for i in range(protocol_size['Command']):
            byte_array.append(byte_str[protocol_offsets['Command'] + i])
        self.Command = convertBinaryToUint(byte_array)
        return self.Command

    def getStartADC(self, byte_str):
        byte_array = []
        for i in range(protocol_size['StartADC']):
            byte_array.append(byte_str[protocol_offsets['StartADC'] + i])
        self.StartADC = convertBinaryToInt16(byte_array)
        return self.StartADC

    def getStartDAC(self, byte_str):
        byte_array = []
        for i in range(protocol_size['StartDAC']):
            byte_array.append(byte_str[protocol_offsets['StartDAC'] + i])
        self.StartDAC = convertBinaryToInt16(byte_array)
        return self.StartDAC

    def getQuantityChannelADC(self, byte_str):
        byte_array = []
        for i in range(protocol_size['QuantityChannelADC']):
            byte_array.append(byte_str[protocol_offsets['QuantityChannelADC'] + i])
        self.QuantityChannelADC = convertBinaryToUint(byte_array)
        return self.QuantityChannelADC

    def getQuantityChannelDAC(self, byte_str):
        byte_array = []
        for i in range(protocol_size['QuantityChannelDAC']):
            byte_array.append(byte_str[protocol_offsets['QuantityChannelDAC'] + i])
        self.QuantityChannelDAC = convertBinaryToUint(byte_array)
        return self.QuantityChannelDAC

    def getTypeDataADC(self, byte_str):
        byte_array = []
        for i in range(protocol_size['TypeDataADC']):
            byte_array.append(byte_str[protocol_offsets['TypeDataADC'] + i])
        self.TypeDataADC = convertBinaryToUint(byte_array)
        return self.TypeDataADC

    def getTypeDataDAC(self, byte_str):
        byte_array = []
        for i in range(protocol_size['TypeDataDAC']):
            byte_array.append(byte_str[protocol_offsets['TypeDataDAC'] + i])
        self.TypeDataDAC = convertBinaryToUint(byte_array)
        return self.TypeDataDAC

    def getChannelADC(self, byte_str):
        byte_array = []
        for i in range(protocol_size['ChannelADC']):
            byte_array.append(byte_str[protocol_offsets['ChannelADC'] + i])
        self.ChannelADC = convertBinaryToUint(byte_array)
        return self.ChannelADC

    def getChannelDAC(self, byte_str):
        byte_array = []
        for i in range(protocol_size['ChannelDAC']):
            byte_array.append(byte_str[protocol_offsets['ChannelDAC'] + i])
        self.ChannelDAC = convertBinaryToUint(byte_array)
        return self.ChannelDAC

    def getICPChannel(self, byte_str):
        byte_array = []
        for i in range(protocol_size['ICPChannel']):
            byte_array.append(byte_str[protocol_offsets['ICPChannel'] + i])
        self.ICPChannel = convertBinaryToUint(byte_array)
        return self.ICPChannel

    def getWorkChADC(self, byte_str):
        byte_array = []
        for i in range(protocol_size['WorkChADC']):
            byte_array.append(byte_str[protocol_offsets['WorkChADC'] + i])
        self.WorkChADC = convertBinaryToUint(byte_array)
        return self.WorkChADC

    def getWorkChDAC(self, byte_str):
        byte_array = []
        for i in range(protocol_size['WorkChDAC']):
            byte_array.append(byte_str[protocol_offsets['WorkChDAC'] + i])
        self.WorkChDAC = convertBinaryToUint(byte_array)
        return self.WorkChDAC

    def getCodAmplify(self, byte_str):
        byte_array = []
        for i in range(protocol_size['CodAmplify']):
            byte_array.append(byte_str[protocol_offsets['CodAmplify'] + i])
        self.CodAmplify = convertBinaryToUint(byte_array)
        return self.CodAmplify

    def getModaADC(self, byte_str):
        byte_array = []
        for i in range(protocol_size['ModaADC']):
            byte_array.append(byte_str[protocol_offsets['ModaADC'] + i])
        self.ModaADC = convertBinaryToUint(byte_array)
        return self.ModaADC

    def getRateADC(self, byte_str):
        byte_array = []
        for i in range(protocol_size['RateADC']):
            byte_array.append(byte_str[protocol_offsets['RateADC'] + i])
        self.RateADC = convertBinaryToUint(byte_array)
        return self.RateADC

    def getRateDAC(self, byte_str):
        byte_array = []
        for i in range(protocol_size['RateDAC']):
            byte_array.append(byte_str[protocol_offsets['RateDAC'] + i])
        self.RateDAC = convertBinaryToUint(byte_array)
        return self.RateDAC

    def getUsefulDataADC(self, byte_str):
        byte_array = []
        for i in range(protocol_size['UsefulDataADC']):
            byte_array.append(byte_str[protocol_offsets['UsefulDataADC'] + i])
        self.UsefulDataADC = convertBinaryToUint(byte_array)
        return self.UsefulDataADC

    def getDigitalInput(self, byte_str):
        byte_array = []
        for i in range(protocol_size['DigitalInput']):
            byte_array.append(byte_str[protocol_offsets['DigitalInput'] + i])
        self.DigitalInput = convertBinaryToUint(byte_array)
        return self.DigitalInput

    def getDigitalOutput(self, byte_str):
        byte_array = []
        for i in range(protocol_size['DigitalOutput']):
            byte_array.append(byte_str[protocol_offsets['DigitalOutput'] + i])
        self.DigitalOutput = convertBinaryToUint(byte_array)
        return self.DigitalOutput

    def getVersionDSP(self, byte_str):
        byte_array = []
        for i in range(protocol_size['VersionDSP']):
            byte_array.append(byte_str[protocol_offsets['VersionDSP'] + i])
        self.VersionDSP = convertBinaryToString(byte_array)
        return self.VersionDSP

    def getDeviceName(self, byte_str):
        byte_array = []
        for i in range(protocol_size['DeviceName']):
            byte_array.append(byte_str[protocol_offsets['DeviceName'] + i])
        self.DeviceName = convertBinaryToString(byte_array)
        return self.DeviceName

    def getSerialNumber(self, byte_str):
        byte_array = []
        for i in range(protocol_size['SerialNumber']):
            byte_array.append(byte_str[protocol_offsets['SerialNumber'] + i])
        self.SerialNumber = convertBinaryToUint(byte_array)
        return self.SerialNumber

    def getDigitalOutEnable(self, byte_str):
        byte_array = []
        for i in range(protocol_size['DigitalOutEnable']):
            byte_array.append(byte_str[protocol_offsets['DigitalOutEnable'] + i])
        self.DigitalOutEnable = convertBinaryToUint(byte_array)
        return self.DigitalOutEnable

    def getDigitalResolutionADC(self, byte_str):
        byte_array = []
        for i in range(protocol_size['DigitalResolutionADC']):
            byte_array.append(byte_str[protocol_offsets['DigitalResolutionADC'] + i])
        self.DigitalResolutionADC = convertBinaryToFloatArray(byte_array)
        return self.DigitalResolutionADC

    def getDigitalResolutionDAC(self, byte_str):
        byte_array = []
        for i in range(protocol_size['DigitalResolutionDAC']):
            byte_array.append(byte_str[protocol_offsets['DigitalResolutionDAC'] + i])
        self.DigitalResolutionDAC = convertBinaryToFloatArray(byte_array)
        return self.DigitalResolutionDAC

    def setCommand(self, command: np.uint16):
        self.Command = command
    def setStartADC(self, startADC: np.int16):
        self.StartADC = startADC

    def setStartDAC(self, startDAC: np.int16):
        self.StartDAC = startDAC
    def setRestart(self, Restart:np.uint16):
        self.Restart = Restart
    # def setQuantityChannelADC(self, quantityChannelADC: np.uint16):
    #     self.QuantityChannelADC = quantityChannelADC

    # def setQuantityChannelDAC(self, quantityChannelDAC: np.uint16):
    #     self.QuantityChannelDAC = quantityChannelDAC

    # def setTypeDataADC(self, typeDataADC: np.uint8):
    #     self.TypeDataADC = typeDataADC

    # def setTypeDataDAC(self, typeDataDAC: np.uint8):
    #     self.TypeDataDAC = typeDataDAC

    def setChannelADC(self, channelADC: np.uint16):
        self.ChannelADC = channelADC

    def setChannelDAC(self, channelDAC: np.uint16):
        self.ChannelDAC = channelDAC

    def setICPChannel(self, ICPChannel: np.uint8):
        self.ICPChannel = ICPChannel

    def setWorkChADC(self, workChADC: np.uint8):
        self.WorkChADC = workChADC

    def setWorkChDAC(self, workChDAC: np.uint8):
        self.WorkChDAC = workChDAC

    def setCodAmplify(self, codAmplify: np.uint8):
        self.CodAmplify = codAmplify

    def setModaADC(self, modaADC: np.uint8):
        self.ModaADC = modaADC

    def setRateADC(self, rateADC: np.uint16):
        self.RateADC = rateADC

    def setRateDAC(self, rateDAC: np.uint16):
        self.RateDAC = rateDAC

    def setUsefulDataADC(self, usefulDataADC: np.uint16):
        self.UsefulDataADC = usefulDataADC

    # def setDigitalInput(self, digitalInput: np.uint8):
    #     self.DigitalInput = digitalInput

    def setDigitalOutput(self, digitalOutput: np.uint8):
        self.DigitalOutput = digitalOutput

    # def setVersionDSP(self, versionDSP: str):
    #     self.VersionDSP = versionDSP

    # def setDeviceName(self, deviceName: str):
    #     self.DeviceName = deviceName

    # def setSerialNumber(self, serialNumber: np.uint32):
    #     self.SerialNumber = serialNumber

    def setDigitalOutEnable(self, digitalOutEnable: np.uint8):
        self.DigitalOutEnable = digitalOutEnable

    # def setDigitalResolutionADC(self, digitalResolutionADC: list[float]):
    #     self.DigitalResolutionADC = digitalResolutionADC
    #
    # def setDigitalResolutionDAC(self, digitalResolutionDAC: list[float]):
    #     self.DigitalResolutionDAC = digitalResolutionDAC


    def convertSelfToBinaryString(self):
        result = list(self.BinaryCommand)
        result = self.setToBinaryCommand(result)
        result = self.setToBinaryStartADC(result)
        result = self.setToBinaryStartDAC(result)
        result = self.setToBinaryRestart(result)
        # result = self.setToBinaryQuantityChannelADC(result)
        # result = self.setToBinaryQuantityChannelDAC(result)
        # result = self.setToBinaryTypeDataADC(result)
        # result = self.setToBinaryTypeDataDAC(result)
        result = self.setToBinaryChannelADC(result)
        result = self.setToBinaryChannelDAC(result)
        result = self.setToBinaryICPChannel(result)
        result = self.setToBinaryWorkChADC(result)
        result = self.setToBinaryWorkChDAC(result)
        result = self.setToBinaryCodAmplify(result)
        result = self.setToBinaryModaADC(result)
        result = self.setToBinaryRateADC(result)
        result = self.setToBinaryRateDAC(result)
        result = self.setToBinaryUsefulDataADC(result)
        # result = self.setToBinaryDigitalInput(result)
        result = self.setToBinaryDigitalOutput(result)
        # result = self.setToBinaryVersionDSP(result)
        # result = self.setToBinaryDeviceName(result)
        # result = self.setToBinarySerialNumber(result)
        result = self.setToBinaryDigitalOutEnable(result)
        # print('bytes(result): ',bytes(result))
        return bytes(result)

    def convertSelfToBinary512String(self):
        result = list(self.BinaryCommand)[0:512]
        result = self.setToBinaryCommand(result)
        result = self.setToBinaryStartADC(result)
        result = self.setToBinaryStartDAC(result)
        result = self.setToBinaryRestart(result)
        # result = self.setToBinaryQuantityChannelADC(result)
        # result = self.setToBinaryQuantityChannelDAC(result)
        # result = self.setToBinaryTypeDataADC(result)
        # result = self.setToBinaryTypeDataDAC(result)
        result = self.setToBinaryChannelADC(result)
        result = self.setToBinaryChannelDAC(result)
        result = self.setToBinaryICPChannel(result)
        result = self.setToBinaryWorkChADC(result)
        result = self.setToBinaryWorkChDAC(result)
        result = self.setToBinaryCodAmplify(result)
        result = self.setToBinaryModaADC(result)
        result = self.setToBinaryRateADC(result)
        result = self.setToBinaryRateDAC(result)
        result = self.setToBinaryUsefulDataADC(result)
        # result = self.setToBinaryDigitalInput(result)
        result = self.setToBinaryDigitalOutput(result)
        # result = self.setToBinaryVersionDSP(result)
        # result = self.setToBinaryDeviceName(result)
        # result = self.setToBinarySerialNumber(result)
        result = self.setToBinaryDigitalOutEnable(result)
        print('bytes(result): ',bytes(result))
        return bytes(result)

    def setToBinaryCommand(self, binary_string):
        binary_string[protocol_offsets['Command']:protocol_offsets['Command'] + protocol_size['Command']] = convertUintToBinary(self.Command)
        return binary_string
    def setToBinaryStartADC(self, binary_string):
        binary_string[protocol_offsets['StartADC']:protocol_offsets['StartADC'] + protocol_size['StartADC']] = convertInt16ToBinary(self.StartADC)
        return binary_string
    def setToBinaryStartDAC(self, binary_string):
        binary_string[protocol_offsets['StartDAC']:protocol_offsets['StartDAC'] + protocol_size['StartDAC']] = convertInt16ToBinary(self.StartDAC)
        return binary_string

    def setToBinaryRestart(self, binary_string):
        binary_string[protocol_offsets['Restart']:protocol_offsets['Restart'] + protocol_size['Restart']] = convertUint16ToBinary(self.Restart)
        return binary_string
    # def setToBinaryQuantityChannelADC(self, binary_string):
    #     binary_string[protocol_offsets['QuantityChannelADC']:protocol_offsets['QuantityChannelADC'] + protocol_size['QuantityChannelADC']] = convertUintToBinary(self.QuantityChannelADC)
    #     return binary_string

    # def setToBinaryQuantityChannelDAC(self, binary_string):
    #     binary_string[protocol_offsets['QuantityChannelDAC']:protocol_offsets['QuantityChannelDAC'] + protocol_size['QuantityChannelDAC']] = convertUintToBinary(self.QuantityChannelDAC)
    #     return binary_string

    # def setToBinaryTypeDataADC(self, binary_string):
    #     binary_string[protocol_offsets['TypeDataADC']:protocol_offsets['TypeDataADC'] + protocol_size['TypeDataADC']] = convertUintToBinary(self.TypeDataADC)
    #     return binary_string

    # def setToBinaryTypeDataDAC(self, binary_string):
    #     binary_string[protocol_offsets['TypeDataDAC']:protocol_offsets['TypeDataDAC'] + protocol_size['TypeDataDAC']] = convertUintToBinary(self.TypeDataDAC)
    #     return binary_string

    def setToBinaryChannelADC(self, binary_string):
        binary_string[protocol_offsets['ChannelADC']:protocol_offsets['ChannelADC'] + protocol_size['ChannelADC']] = convertUintToBinary(self.ChannelADC)
        return binary_string

    def setToBinaryChannelDAC(self, binary_string):
        binary_string[protocol_offsets['ChannelDAC']:protocol_offsets['ChannelDAC'] + protocol_size['ChannelDAC']] = convertUintToBinary(self.ChannelDAC)
        return binary_string

    def setToBinaryICPChannel(self, binary_string):
        binary_string[protocol_offsets['ICPChannel']:protocol_offsets['ICPChannel'] + protocol_size['ICPChannel']] = convertUintToBinary(self.ICPChannel)
        return binary_string

    def setToBinaryWorkChADC(self, binary_string):
        binary_string[protocol_offsets['WorkChADC']:protocol_offsets['WorkChADC'] + protocol_size['WorkChADC']] = convertUintToBinary(self.WorkChADC)
        return binary_string

    def setToBinaryWorkChDAC(self, binary_string):
        binary_string[protocol_offsets['WorkChDAC']:protocol_offsets['WorkChDAC'] + protocol_size['WorkChDAC']] = convertUintToBinary(self.WorkChDAC)
        return binary_string

    def setToBinaryCodAmplify(self, binary_string):
        binary_string[protocol_offsets['CodAmplify']:protocol_offsets['CodAmplify'] + protocol_size['CodAmplify']] = convertUintToBinary(self.CodAmplify)
        return binary_string


    def setToBinaryModaADC(self, binary_string):
        binary_string[protocol_offsets['ModaADC']:protocol_offsets['ModaADC'] + protocol_size['ModaADC']] = convertUintToBinary(self.ModaADC)
        return binary_string


    def setToBinaryRateADC(self, binary_string):
        binary_string[protocol_offsets['RateADC']:protocol_offsets['RateADC'] + protocol_size['RateADC']] = convertUintToBinary(self.RateADC)
        return binary_string


    def setToBinaryRateDAC(self, binary_string):
        binary_string[protocol_offsets['RateDAC']:protocol_offsets['RateDAC'] + protocol_size['RateDAC']] = convertUintToBinary(self.RateDAC)
        return binary_string

    def setToBinaryUsefulDataADC(self, binary_string):
        binary_string[
        protocol_offsets['UsefulDataADC']:protocol_offsets['UsefulDataADC'] + protocol_size['UsefulDataADC']] = convertUintToBinary(
            self.UsefulDataADC)
        return binary_string

    # def setToBinaryDigitalInput(self, binary_string):
    #     binary_string[protocol_offsets['DigitalInput']:protocol_offsets['DigitalInput'] + protocol_size['DigitalInput']] = convertUintToBinary(self.DigitalInput)
    #     return binary_string


    def setToBinaryDigitalOutput(self, binary_string):
        binary_string[protocol_offsets['DigitalOutput']:protocol_offsets['DigitalOutput'] + protocol_size['DigitalOutput']] = convertUintToBinary(self.DigitalOutput)
        return binary_string


    # def setToBinaryVersionDSP(self, binary_string):
    #     binary_string[protocol_offsets['VersionDSP']:protocol_offsets['VersionDSP'] + protocol_size['VersionDSP']] = convertUintToBinary(self.VersionDSP)
    #     return binary_string


    # def setToBinaryDeviceName(self, binary_string):
    #     binary_string[protocol_offsets['DeviceName']:protocol_offsets['DeviceName'] + protocol_size['DeviceName']] = convertUintToBinary(self.DeviceName)
    #     return binary_string


    # def setToBinarySerialNumber(self, binary_string):
    #     binary_string[protocol_offsets['SerialNumber']:protocol_offsets['SerialNumber'] + protocol_size['SerialNumber']] = convertUintToBinary(self.SerialNumber)
    #     return binary_string


    def setToBinaryDigitalOutEnable(self, binary_string):
        binary_string[protocol_offsets['DigitalOutEnable']:protocol_offsets['DigitalOutEnable'] + protocol_size['DigitalOutEnable']] = convertUintToBinary(self.DigitalOutEnable)
        return binary_string


    # def setToBinaryDigitalOutValue(self, binary_string):
    #     # binary_string[protocol_offsets['DigitalOutValue']:protocol_offsets['DigitalOutValue'] + protocol_size['DigitalOutValue']] = convertUintToBinary(self.DigitalOutValue)
    #     return binary_string
    #
    #
    # def setToBinaryDigitalInValue(self, binary_string):
    #     # return binary_string[protocol_offsets['DigitalInValue']:protocol_offsets['DigitalInValue'] + protocol_size['DigitalInValue']] = convertUintToBinary(self.DigitalInValue)
    #     return binary_string

    def print_all(self):
        print('Command: ', self.Command)
        print('StartADC: ', self.StartADC)
        print('StartDAC: ', self.StartDAC)
        print('Restart: ', self.Restart)
        print('QuantityChannelADC: ', self.QuantityChannelADC)
        print('QuantityChannelDAC: ', self.QuantityChannelDAC)
        print('TypeDataADC: ', self.TypeDataADC)
        print('TypeDataDAC: ', self.TypeDataDAC)
        print('ChannelADC: ', self.ChannelADC)
        print('ChannelDAC: ', self.ChannelDAC)
        print('ICPChannel: ', self.ICPChannel)
        print('WorkChADC: ', self.WorkChADC)
        print('WorkChDAC: ', self.WorkChDAC)
        print('CodAmplify: ', self.CodAmplify)
        print('ModaADC: ', self.ModaADC)
        print('RateADC: ', self.RateADC)
        print('RateDAC: ', self.RateDAC)
        print('UsefulDataADC: ', self.UsefulDataADC)
        print('DigitalInput: ', self.DigitalInput)
        print('DigitalOutput: ', self.DigitalOutput)
        print('VersionDSP: ', self.VersionDSP)
        print('DeviceName: ', self.DeviceName)
        print('SerialNumber: ', self.SerialNumber)
        print('DigitalOutEnable: ', self.DigitalOutEnable)
        print('DigitalResolutionADC: ')
        for i in range(len(self.DigitalResolutionADC)):
            print(self.DigitalResolutionADC[i])

        print('DigitalResolutionDAC:')
        for i in range(len(self.DigitalResolutionDAC)):
            print(self.DigitalResolutionDAC[i])



