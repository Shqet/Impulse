import datetime
import serial
import threading
from statuses import setStatus

class uart1():
    def __init__(self, port='/dev/ttyAMA2'):
    #def __init__(self, port='/dev/ttyUSB0'):
        self.port = port
        self.ser = self.port_open(port)
        self.read = False
        self.flag = False
    def port_open(self, port):
        #try:
            self.port = port
            ser = serial.Serial(
                    # Serial Port to read the data from
            port = port,

                    # Rate at which the information is shared to the communication channel
            baudrate = 1000000,

                    # Applying Parity Checking (none in this case)
                    # parity=serial.PARITY_NONE,

                    # Pattern of Bits to be read
            stopbits = serial.STOPBITS_ONE,

                    # Total number of bits to be read
            bytesize = serial.EIGHTBITS,
            )
            ser.timeout = 1
            #ser.open()
            self.flag=True
        #except serial.serialutil.SerialException:
                
            #ser=None
            #self.flag = False
            #print("not connected to uart")
            return ser

    def port_refresh(self):
        if not self.flag:
            return
        self.ser.close()
        self.ser = self.port_open(self.port)

    def start_read(self, filename = 'uart'+datetime.datetime.now().strftime('%d-%m-%Y_%H-%M-%S')+'.bin'):
        #if not self.flag:
        #    print('uart read dont work')
        #    return
        self.ser = self.port_open(self.port)
        filename = filename+datetime.datetime.now().strftime('%d-%m-%Y_%H-%M-%S')+'.bin'
        setStatus('writeFromUART', True)
        self.read = True
        self.ser.flush()
        self.ser.reset_input_buffer()
        thread = threading.Thread(target=self.__read, args=(filename,), daemon=True)
        thread.start()

    def stop_read(self):
    
        if not self.flag:
            
            return
        setStatus('writeFromUART', False)
        self.read = False
        try:
            self.ser.close()
        except:
            pass
        
    def __read(self, filename = 'uart.bin'):
        if not self.flag:
            return
        with(open(filename, 'wb')) as f:
            while self.read:
                #try:
                #tmp = self.ser.read(1)
                try:
                    tmp = self.ser.read(1)
                except serial.serialutil.SerialException:
                    print('exit from read')
                    break
                    
                f.write(tmp)
                #print(tmp)
                #except:
                    #print("uart read stopped")
                    #break
        print("uart read stopped")
        
        
import time
if __name__=="__main__":
    uart = uart1()
    uart.start_read('1')
    time.sleep(5)
    uart.stop_read()
    

    