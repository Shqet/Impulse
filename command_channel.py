import numpy as np
import socket
import time

from global_variables import zet230IP, commandPort, ADC_Port, CAP_Port
from protocol import zet230_protocol
from some_help_function import ones
import threading


class command_channel:
    def __init__(self, soc: socket.socket = None):
        self.__socket = soc
        self.__command_protocol = zet230_protocol()
        self.ask = False
        thread = threading.Thread(target=self.questionAreYouOk,daemon=True)
        thread.start()    

    def set_socket(self, soc: socket.socket):
        self.__socket = soc

    def __messaging(self):
        self.__socket.send(self.__command_protocol.convertSelfToBinaryString())
        tmp = self.__socket.recv(1024)
        if len(tmp)<1024:
            tmp = [0]*1024
        self.__command_protocol.update(tmp)

    def getInfo(self) -> zet230_protocol:
        self.__command_protocol = zet230_protocol()
        self.__messaging()
        countError = 0
        #raise ConnectionError("Неккоректное чтение данных с ZET230!")
        while self.__command_protocol.DeviceName[0:6] != 'ZET230':
            countError+=1
            if countError>=100:
                raise ConnectionError("Неккоректное чтение данных с ZET230!")
            print('Получено неккоректное имя устройства. Повторная попытка...')
            #time.sleep(1)
            self.__messaging()
        print('функция getInfo успешно выполнена')
        return self.__command_protocol

    def putInfo(self, zet230Protocol: zet230_protocol, usefulDataADC=480, channelADC=15,
                channelDAC=0, startADC=1, startDAC=0) -> zet230_protocol:
        """
        Sends new settings to ZET230 device.

        :param zet230Protocol: The results of the getInfo method.
        :param usefulDataADC: The number of useful ADC words (2-byte).
        :param channelADC: The ADC mask (binary representation 0x0000).
        :param channelDAC: The DAC mask (binary representation 0x0000).
        :param startADC: The ADC start command.
        :param startDAC: The DAC start command.

        :return: The response from the ZET230 device.
        """
        # Set the command to send new settings
        zet230Protocol.setCommand(np.uint16(18))

        # Set the useful data ADC
        zet230Protocol.setUsefulDataADC(np.uint16(usefulDataADC))

        # Set the ADC mask
        zet230Protocol.setChannelADC(np.uint32(channelADC))

        # Set the DAC mask
        zet230Protocol.setChannelDAC(np.uint32(channelDAC))

        # Set the ADC start command
        zet230Protocol.setStartADC(np.int16(startADC))

        # Set the DAC start command
        zet230Protocol.setStartDAC(np.int16(startDAC))

        # Set the number of active ADC channels
        zet230Protocol.setWorkChADC(np.uint8(ones(channelADC)))

        # Set the ADC mode (0..4)
        zet230Protocol.setModaADC(np.uint8(1))

        # Set the ADC sampling rate
        zet230Protocol.setRateADC(np.uint16(1))
        tmp = zet230_protocol()
        tmp.update(zet230Protocol.convertSelfToBinaryString())
        # Send the command to the device and receive the response
        self.__messaging()

        # Return the response
        #self.__command_protocol = self.getInfo()
        return tmp

    def restart(self):
        """
        После перезапуска ZET230 без ответа отключается от всех каналов
        :return:
        """
        self.__command_protocol = zet230_protocol()
        self.__command_protocol.setCommand(np.uint16(519))
        self.__command_protocol.setRestart(np.uint16(1))
        self.__socket.send(self.__command_protocol.convertSelfToBinaryString())
        self.__socket.close()

    def questionAreYouOk(self):
        #print("Запуск потока question are you ok")
        while 1:
            #print("очередная итерация цикла are you")
            if self.ask==True:
            #    print("Попытка ативации функции GetInfo()")
                self.getInfo()
                self.__command_protocol.print_all()
            time.sleep(60)
    
    def startReadADC(self):
        self.__command_protocol = self.getInfo()
        
        self.__command_protocol = self.putInfo(self.__command_protocol, usefulDataADC=480, channelADC=15, channelDAC=0, startADC=1, startDAC=0)
        print("Команда на чтение запущена")
        self.ask = True
        return self.__command_protocol

    def waitReadADC(self):
        self.ask=False
        self.__command_protocol = self.getInfo()
        self.__command_protocol = self.putInfo(self.__command_protocol, usefulDataADC=480, channelADC=15, channelDAC=0, startADC=-1, startDAC=0)
        return self.__command_protocol

    def stopReadADC(self):
        self.__command_protocol = self.getInfo()
        self.__command_protocol = self.putInfo(self.__command_protocol, usefulDataADC=480, channelADC=15, channelDAC=0, startADC=0, startDAC=0)
        return self.__command_protocol