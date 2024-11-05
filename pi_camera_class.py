import time
from libcamera import controls
import datetime
import os
from picamera2.encoders import H264Encoder
import cv2
from picamera2 import Picamera2
from picamera2 import MappedArray
from statuses import setStatus

#frame_width = 800
#frame_height = 600

#camera = Picamera2(0)
#camera.configure(camera.create_preview_configuration(main={"format": 'XRGB8888', "size": (frame_width,frame_height)}))
#camera.start()
path = os.path.dirname(os.path.realpath(__file__))
print("path: ", path)
tmp_frame = cv2.resize(cv2.imread(path+r'/1.jpg',cv2.IMREAD_COLOR),(800, 600))



def generate_frames():
    global tmp_frame
    ret, buffer = cv2.imencode('.jpg', tmp_frame)
    frame = buffer.tobytes()
    yield (b'--frame\r\n'
                  b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')



class Picamera():
    def __init__(self, camera_number = 0, width = 800, height = 600, frame_rate = 60.0):
        
        self.camera = Picamera2(camera_number)
        self.camera.configure(self.camera.create_preview_configuration(main={"format": 'XRGB8888', "size": (width,height)}))
        self.camera.set_controls({"FrameRate":frame_rate})
        #self.camera.set_controls({"AfMode": controls.AfModeEnum.Continuous})
        
        self.camera.start()
        
        self.camera.pre_callback = self.apply_timestamp
        
        setStatus('connectToPiCamera', "True")
        self.time_start = time.time()
        
        self.colour = (0, 255, 0)
        self.origin = (0, 30)
        self.font = cv2.FONT_HERSHEY_SIMPLEX
        self.scale = 1
        self.thickness = 2
        


    def apply_timestamp(self,request):
        timestamp = str(round(time.time()-self.time_start,3))
        with MappedArray(request, "main") as m:
            cv2.putText(m.array, timestamp, self.origin, self.font, self.scale, self.colour, self.thickness)



    def get_camera_frame(self):
        success,  frame = self.camera.read()
        ret, buffer = cv2.imencode('.jpg', frame)
        return buffer.tobytes()

    def generate_frames(self):
        while True:
            frame = self.camera.capture_array()
            ret, buffer = cv2.imencode('.jpg', frame)
            frame = buffer.tobytes()
            yield (b'--frame\r\n'
                  b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
        #yield (b'--frame\r\n'
         #     b'Content-Type: image/jpeg\r\n\r\n' + b'\r\n')



    def pi_camera_start(self, path):
        encoder = H264Encoder(bitrate=10000000)
        self.time_start = time.time()
        self.camera.start_recording(encoder, path + datetime.datetime.now().strftime('%d-%m-%Y_%H-%M-%S')  +'.h264')
        
        print("Начинаем!")
        print(path + '/' + datetime.datetime.now().strftime('%d-%m-%Y_%H-%M-%S') + '.h264')
        #setStatus('writeFromPiCamera', "True")



    def pi_camera_stop(self):
        self.camera.stop_recording()
        self.camera.start()
    #camera.start()
    #setStatus('writeFromPiCamera', "False")




    # return (Response(generate_frames(), mimetype='multipart/x-mixed-replace; boundary=frame'))#, mimetype='multipart/x-mixed-replace; boundary=frame'

