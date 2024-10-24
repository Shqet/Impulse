import datetime
import socket
import threading
from typing import BinaryIO

from some_help_function import checkNullByteArray


class adcChannel():
    __start_read_message = []#Массив функций вызываемых при начале чтения данных
    __stop_read_message = [] #Массив функций вызываемых при окончании чтения данных

    def __init__(self, soc: socket.socket = None):
        self.socket = soc

    def setSocket(self, soc: socket.socket):
        self.socket = soc

    def connect_function_to_start_read(self, function: callable):
        try:
            self.__start_read_message.index(function)
        except ValueError:
            self.__start_read_message.append(function)


    def connect_function_to_stop_read(self, function: callable):
        try:
            self.__stop_read_message.index(function)
        except ValueError:
            self.__stop_read_message.append(function)

    def disconnect_function_to_start_read(self, function: callable):
        self.__start_read_message.remove(function)

    def disconnect_function_to_stop_read(self, function: callable):
        self.__stop_read_message.remove(function)

    def disconnect_all(self):
        self.__start_read_message = []
        self.__stop_read_message = []

    def __startReadMessage(self):
        for i in range(len(self.__start_read_message)):
            self.__start_read_message[i]()

    def __stopReadMessage(self):
        for i in range(len(self.__stop_read_message)):
            self.__stop_read_message[i]()

    def readBegin(self, file_head:bytes = b'',result_filename: str = "result"):
        result_filename = result_filename + '_' + datetime.datetime.now().strftime('%d-%m-%Y_%H-%M-%S') +'.DAT'
        # result_filename = result_filename + '.DAT'
        with open(result_filename, 'wb') as f:
            f.write(file_head)
            print("file_head:", file_head)
        thread = threading.Thread(target=self.__read, args=(result_filename,))
        thread.start()

        pass

    def __read(self, result_filename: str = "result.DAT"):
        f = open(result_filename, 'ab+')
        self.__startReadMessage()
        countNull = 0
        print("Поток чтения ADC запущен")
        while 1:
            if not self.__read_data(f):
                countNull += 1
            else:
                countNull = 0

            if countNull > 10:
                #print("Ошибка чтения")
                break
                
        self.__stopReadMessage()
        f.close()

    def __read_data(self, file: BinaryIO) -> bool:
        data = b''
        try:
            data = self.socket.recv(1024)
        except TimeoutError:
            print("порт отвалился")
            return False
        if checkNullByteArray(data):#Нулевые строки не пишем
            print("error data:", data)
            return False
        if len(data) == 1024:#Короткие тоже не пишем
            file.write(data)
            # print("data:", data)
        return True