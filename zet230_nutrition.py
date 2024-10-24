
from time import sleep
#GPIO.setwarnings(False)
#GPIO.setmode(GPIO.BCM)
#GPIO.setup(4, GPIO.OUT)

import gpiod
from time import sleep
#GPIO.setwarnings(False)
#GPIO.setmode(GPIO.BCM)
#GPIO.setup(4, GPIO.OUT)
#GPIO.setup(17, GPIO.OUT)

chip = gpiod.Chip('gpiochip4')
zet_nut = chip.get_line(4)
zet_nut.request(consumer = "LED", type = gpiod.LINE_REQ_DIR_OUT)
mode_switch = chip.get_line(17)
mode_switch.request(consumer = "LED", type = gpiod.LINE_REQ_DIR_OUT)



def zet230_on():
    #GPIO.output(4,1)
    zet_nut.set_value(1)
    pass
def zet230_off():
    #GPIO.output(4,0)
    zet_nut.set_value(0)
    pass
def mode_on():
    #GPIO.output(17,1)
    mode_switch.set_value(1)
    pass
def mode_off():
    #GPIO.output(17,0)
    mode_switch.set_value(0)
    pass    




    

if __name__ == "__main__":
    mode_on()
    sleep(1)
    mode_off()