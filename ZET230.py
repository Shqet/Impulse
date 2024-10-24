import datetime
import time
import socket
import threading

from ADC_channel import adcChannel
from command_channel import command_channel
from protocol import zet230_protocol
from some_help_function import connect_to_command_socket, connect_to_cap_socket, connect_to_adc_socket
from zet230_nutrition import zet230_on, zet230_off

class ZET230:
    __command_socket:socket.socket = None
    __adc_socket:socket.socket = None
    __cap_socket:socket.socket = None

    __adc_channel:adcChannel = None
    __command_channel:command_channel = None

    __successful_connect_message = []#Функции вызываемые при успешном подключении к ZET230
    __disconnect_message = []#Функции вызываемые при отключении от ZET230

    __start_read_adc_message = []#Функции вызываемые при начале чтения данных
    __stop_read_adc_message = []

    def add_start_read_adc_message(self):
        for item in self.__start_read_adc_message:
            try:
                self.__adc_channel.connect_function_to_start_read(item)
            except AttributeError:
                pass

    def add_stop_read_adc_message(self):
        #self.__adc_channel.disconnect_all()
        for item in self.__stop_read_adc_message:
            
            self.__adc_channel.connect_function_to_stop_read(item)

    def connect_function_to_start_read(self, function: callable):
        try:
            self.__start_read_adc_message.index(function)
        except ValueError:
            self.__start_read_adc_message.append(function)

    # def connect_to_adc_channel_start_read_function(self):
    #     for item in self.__start_read_adc_message:
    #         self.__adc_channel.connect_function_to_start_read(item)

    def connect_function_to_stop_read(self, function: callable):
        try:
            self.__stop_read_adc_message.index(function)
        except ValueError:
            self.__stop_read_adc_message.append(function)

    # def connect_to_adc_channel_stop_read_function(self):
    #     for item in self.__stop_read_adc_message:
    #         self.__adc_channel.connect_function_to_stop_read(item)


    def disconnect_function_to_start_read(self, function: callable):
        self.__start_read_adc_message.remove(function)

    def disconnect_function_to_stop_read(self, function: callable):
        self.__stop_read_adc_message.remove(function)

    def connect_function_to_successful_connect(self, function: callable):
        self.__successful_connect_message.append(function)

    def connect_function_to_disconnect(self, function: callable):
        self.__disconnect_message.append(function)

    def disconnect_function_to_successful_connect(self, function: callable):
        self.__successful_connect_message.remove(function)

    def disconnect_function_to_disconnect(self, function: callable):
        self.__disconnect_message.remove(function)

    def disconnect_all(self):
        self.__successful_connect_message = []
        self.__disconnect_message = []

    def __init__(self):
        zet230_off()
        self.zet230 = zet230_protocol()
        self.ExpectationFlag=False
        #thread = threading.Thread(target=self.cap_socket_trigger,)
        #thread.start()
        
        
    def cap_socket_trigger(self):
        while 1:
            try:
                self.__cap_socket.recv(1024)
            except:
                pass
            finally:
                print("socket_trigger is done!")
                time.sleep(30)
                
    def recconect(self):
        self.disconnect()
        self.connect()

    def connect(self):
        print("Подключение к ZET230...")

        #if  self.__command_socket is not None and self.__adc_socket is not None and self.__cap_socket is not None:
        #    print("Подключение к ZET230 уже установлено")
        #    return
        zet230_on()

        while 1:
            try:
                
                
                #print("1")
                self.__command_socket = connect_to_command_socket()
                self.__adc_socket = connect_to_adc_socket()
                self.__cap_socket = connect_to_cap_socket()
                
                break
            except:
                pass

        for i in range(len(self.__successful_connect_message)):
            self.__successful_connect_message[i]()


        self.__adc_channel = adcChannel(self.__adc_socket)
        self.__command_channel = command_channel(self.__command_socket)
        print("Подключение к ZET230 прошло успешно")
        #self.startExpectation()
    
    #def startExpectation(self, time1=0 ):
    #    
    #    thread = threading.Thread(target=self.expectation,args = (time1,))
    #    thread.start()
        
    #def stopExpectation(self):
    #    self.ExpectationFlag = False
    

    #def expectation(self,time1):
    #    time.sleep(time1)
    #    self.ExpectationFlag = True
    #    while self.ExpectationFlag==True:
            
    #        self.__command_channel.getInfo()
    #        time.sleep(20)
    def startReadADC(self, result_filename='result'):
        #self.stopExpectation()
        #time.sleep(1)
        print("Чтение данных с ZET230...")
        self.add_start_read_adc_message()
        self.__adc_channel.connect_function_to_stop_read(self.finishReadADC)
        self.zet230 = self.__command_channel.startReadADC()
        self.__adc_channel.readBegin(self.zet230.convertSelfToBinary512String(), result_filename=result_filename)
    

    def stopReadADC(self):
        print("Завершение чтения данных с ZET230...")
        self.add_stop_read_adc_message()
        self.__command_channel.waitReadADC()

    def finishReadADC(self):
        print("Чтение данных с ZET230 завершено")
        try:
            self.__command_channel.stopReadADC()
        except TimeoutError:
            pass
        #self.startExpectation(10)
        self.disconnect()


    def disconnect(self):
        print("Отключение от ZET230...")
        zet230_off()
        for item in self.__disconnect_message:
            item()
        try:
            self.__command_socket.close()
        except:
            pass
        finally:
            self.__command_socket=None
        try:
            self.__adc_socket.close()
        except:
            pass
        finally:
            self.__adc_socket = None
        try:
            self.__cap_socket.close()
        except:
            pass
        finally:
            self.__cap_socket = None
        print("Отключение от ZET230 прошло успешно")

    def restart(self):
        self.__command_channel.restart()
        try:
            self.disconnect()
        finally:
            self.connect()
