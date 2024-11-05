from gpiozero import PWMLED
from time import sleep

led = PWMLED(12)



try:
  # fade in and out forever
  led.blink(0.097,0.003,0,0,None, True)
  while True:
      pass
    #led.value = 0.97
    #fade in
    #for duty_cycle in range(0, 100, 1):
    #  led.value = duty_cycle/100.0
    #  sleep(0.05)

    #fade out
    #for duty_cycle in range(100, 0, -1):
    #  led.value = duty_cycle/100.0
    #  sleep(0.05)
      
except KeyboardInterrupt:
  print("Stop the program and turning off the LED")
  led.value = 0
  pass