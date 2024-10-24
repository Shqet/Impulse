import time

import datetime
import os
from picamera2.encoders import H264Encoder
import cv2
from picamera2 import Picamera2
from picamera2 import MappedArray
from statuses import setStatus

frame_width = 800
frame_height = 600

camera = Picamera2(0)
camera.configure(camera.create_preview_configuration(main={"format": 'XRGB8888', "size": (frame_width,frame_height)}))
camera.start()

setStatus('connectToPiCamera', "True")

colour = (0, 255, 0)
origin = (0, 30)
font = cv2.FONT_HERSHEY_SIMPLEX
scale = 1
thickness = 2
time_start = time.time()




recording = True

def apply_timestamp(request):
    global time_start
    timestamp = str(round(time.time()-time_start,3))
    with MappedArray(request, "main") as m:
        cv2.putText(m.array, timestamp, origin, font, scale, colour, thickness)

camera.pre_callback = apply_timestamp

def get_camera_frame():
    success,  frame = camera.read()
    ret, buffer = cv2.imencode('.jpg', frame)
    return buffer.tobytes()

def generate_frames():
    while True:
        frame = camera.capture_array()
        ret, buffer = cv2.imencode('.jpg', frame)
        frame = buffer.tobytes()
        yield (b'--frame\r\n'
              b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
        #yield (b'--frame\r\n'
         #     b'Content-Type: image/jpeg\r\n\r\n' + b'\r\n')

def start_recording():
    global recording
    recording = True 
    global output
    output = cv2.VideoWriter("path", cv2.VideoWriter_fourcc('a', 'v', 'c', '1'), 30, (1080,1920))

def pi_camera_start(path):
    encoder = H264Encoder(bitrate=10000000)
    global time_start
    time_start = time.time()
    camera.start_recording(encoder, path + str(datetime.datetime.now()) + '.h264')
    
    print("Начинаем!")
    print(path + '/' + str(datetime.datetime.now()) + '.h264')
    #setStatus('writeFromPiCamera', "True")



def pi_camera_stop():
    camera.stop_recording()
    #camera.start()
    #setStatus('writeFromPiCamera', "False")




    # return (Response(generate_frames(), mimetype='multipart/x-mixed-replace; boundary=frame'))#, mimetype='multipart/x-mixed-replace; boundary=frame'
