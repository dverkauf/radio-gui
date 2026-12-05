#!/usr/bin/python3
from time import sleep
from gpiozero import RGBLED
from gpiozero.pins.lgpio import LGPIOFactory

factory = LGPIOFactory()
try:
    with RGBLED(
        red=17, green=27, blue=22,
        active_high=False,
        initial_value=(0, 0, 0),
        pin_factory=factory,
    ) as led:
        try:
            for name, colour in [
                ("RED",   (0.2, 0, 0)),
                ("GREEN", (0, 0.2, 0)),
                ("BLUE",  (0, 0, 0.2)),
                ("WHITE", (0.2, 0.2, 0.2)),
            ]:
                print(name, flush=True)
                led.value = colour
                sleep(3)
                led.off()
                sleep(1)
        finally:
            led.off()
finally:
    factory.close()

print("Finished — LED off.")
