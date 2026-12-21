from zet230_nutrition import close_gpio, mode_off, mode_on, zet230_off, zet230_on


if __name__ == "__main__":
    from time import sleep

    try:
        zet230_on()
        sleep(5)
        zet230_off()
    finally:
        close_gpio()
