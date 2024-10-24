import time
import threading
import datetime
import os
#from picamera2.encoders import H264Encoder
import cv2
#from picamera2 import Picamera2
#from picamera2 import MappedArray
from statuses import setStatus

frame_width = 640
frame_height = 480
colour = (0, 255, 0)
origin = (0, 30)
font = cv2.FONT_HERSHEY_SIMPLEX
scale = 1
thickness = 2
os.system('chmod 0700  /run/user/1000/')

class VNC_camera(object):
    __recording_image = cv2.resize(cv2.imread('1.jpg',cv2.IMREAD_COLOR),(frame_width, frame_height))
    __recording = False
    __output = None
    __time_start = time.time()
    def __init__(self, index=0):
        #try:
        ret, jpeg = cv2.imencode('1.jpg', self.__recording_image)
        self.__recording_image = jpeg.tobytes()
            
            
        #except:
        pass
        self.video = cv2.VideoCapture(index)
        setStatus('connectToPiCamera', "True")
    def __del__(self):
        self.video.release()
        setStatus('connectToPiCamera', "False")
        
    def get_frame(self):
        success, image = self.video.read()
        ret, jpeg = cv2.imencode('.jpg', image)
        return jpeg.tobytes()
    
    
    def start_recording(self, path):
        
        self.__recording = True
        self.__time_start = time.time()
        setStatus('writeFromPiCamera', "True")
        time.sleep(2)
        #self.__output = cv2.VideoWriter(path + str(datetime.datetime.now())+'.avi', cv2.VideoWriter_fourcc('F', 'F', 'V', '1'), 30, (640, 480))
        thread = threading.Thread(target=self.record_video, args=(path,))
        thread.start()
            
    def record_video(self, path):
        filename = path + str(datetime.datetime.now())+'.avi'
        
        output = cv2.VideoWriter(filename, cv2.VideoWriter_fourcc('X','V','I','D'), 10, (int(self.video.get(3)),int(self.video.get(4))))
        try:
            filesize = os.path.getsize(filename)
        except FileNotFoundError:
            filesize = 0
        while self.__recording:
            success, image = self.video.read()
            image = cv2.rotate(image, cv2.ROTATE_180)
            #cv2.imshow("image", image)
            image = self.apply_timestamp(image)
            output.write(image)
            try:
                newfilesize = os.path.getsize(filename)
            except FileNotFoundError:
                newfilesize = 0
            #newfilesize = os.path.getsize(filename)  
            if filesize>= newfilesize:
                self.video.release()
                self.video = cv2.VideoCapture(0)
            else:
                filesize=newfilesize
        output.release()
    
    def stop_recording(self):
        self.__recording = False
        setStatus('writeFromPiCamera', "False")
    def apply_timestamp(self, frame):
        #timestamp = time.strftime('%H:%M:%S %d-%m-%Y')
        timestamp = str(round((time.time()-self.__time_start)*100000)/100000)
        
        cv2.putText(frame, timestamp, origin, font, scale, colour, thickness)
        return frame
            
    def generate_frames(self):
        while True:
            if self.__recording:
                time.sleep(1)
                frame = self.__recording_image
            else:
                try:
                    frame = self.get_frame()
                except cv2.error:
                    continue
            
            yield (b'--frame\r\n'
                  b'Content-Type: image/jpeg\r\n\r\n'+ frame + b'\r\n')    


def apply_timestamp( frame):
        #timestamp = time.strftime('%H:%M:%S %d-%m-%Y')
    timestamp = str(round((time.time())*100000)/100000)
        
    cv2.putText(frame, timestamp, origin, font, scale, colour, thickness)
    return frame
if __name__=="__main__":
    
    cap = cv2.VideoCapture(0)

    output = cv2.VideoWriter('outpy.avi', cv2.VideoWriter_fourcc('X','V','I','D'), 15, (int(cap.get(3)),int(cap.get(4))))
    while True:
        ret, frame = cap.read()
        frame = cv2.rotate(frame, cv2.ROTATE_180)
        cv2.imshow('frame', frame)
        
        if ret:
            frame = apply_timestamp(frame)
            output.write(frame)
            #print(ret)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
    output.release()
    cap.release()
    cv2.destroyAllWindows()
#camera.configure(camera.create_preview_configuration(main={"format": 'XRGB8888', "size": (frame_width,frame_height)}))
#camera.start()


