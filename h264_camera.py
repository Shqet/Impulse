def main():
    import logging
    import uvc

    logging.basicConfig(level=logging.INFO)
    devices = uvc.device_list()
    print("devices: ", devices)
    if not devices:
        raise RuntimeError("No UVC cameras found")
    capture = uvc.Capture(devices[0]["uid"])
    try:
        capture.frame_mode = (1920, 1080, 30)
        with open("out.mjpg", "wb") as output:
            for index in range(300):
                print("frame ", index)
                output.write(capture.get_frame_robust().jpeg_buffer)
        print("done writing")
    finally:
        capture.close()


if __name__ == "__main__":
    main()
