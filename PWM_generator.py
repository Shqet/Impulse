

import gpiod
from time import sleep
import threading

def start_pwm():
    threading.Thread(target = pwm, daemon=True).start()
    

def pwm():
    chip = gpiod.Chip('gpiochip4')
    zet_nut1 = chip.get_line(12)
    zet_nut1.request(consumer = "LED", type = gpiod.LINE_REQ_DIR_OUT)
    while True:
        zet_nut1.set_value(1)
        sleep(0.097)
        zet_nut1.set_value(0)
        sleep(0.003)
