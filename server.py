from flask import Flask, render_template, Response, jsonify, abort, send_file, redirect
from flask_socketio import SocketIO, emit, disconnect
import threading
import datetime
import os
import time

import werkzeug
from pathlib import Path
import os
import datetime as dt




from pi_camera_class import Picamera, generate_frames
#from VNC_camera import VNC_camera
from uart1 import uart1
from ZET230 import ZET230
import statuses
from zet230_nutrition import mode_on, mode_off

#camera = VNC_camera(0)

async_mode = None

app = Flask(__name__, template_folder=r'templates')

socket_ = SocketIO(app, async_mode=async_mode)

zet230 = ZET230()

zet230.connect_function_to_start_read(lambda: statuses.setStatus("writeFromZet230","True"))
zet230.connect_function_to_stop_read(lambda: statuses.setStatus("writeFromZet230","False"))
zet230.connect_function_to_successful_connect(lambda: statuses.setStatus("connectToZet230","True"))
zet230.connect_function_to_disconnect(lambda: statuses.setStatus("connectToZet230","False"))


FolderPath = os.path.dirname(os.path.abspath(__file__))+"/results"
FolderPath_alt = "/media/pi/tt/Imp"
os.makedirs(FolderPath, exist_ok=True)

try:
    imp_cam = Picamera(camera_number = 0, width = 800, height = 600, frame_rate = 60.0)
    imp_cam_flag = True
except IndexError:
    imp_cam = None
    imp_cam_flag=False
try:
    fly_cam = Picamera(camera_number = 1, width = 800, height = 600, frame_rate = 60.0)
    fly_cam_flag = True
except IndexError:
    fly_cam = None
    fly_cam_flag=False    
from PWM_generator import start_pwm    
start_pwm()

uart = uart1()
@socket_.on('reboot', namespace='/test')
def treboot():
    thread = threading.Thread(target=re)
    thread.start()
    disconnect()

@app.route('/back_reports')
def back_reports():
    return redirect('/reports/')

@app.route('/reboot')
def reboot():

    
    thread = threading.Thread(target=re)
    thread.start()
    return render_template('reboot.html')

def re():
    print('reboot')
    time.sleep(5)
    os.system('sudo reboot')

@app.route('/update_data')
def update_data():
    # Logic to fetch updated data
    data = {"connectToZet230": statuses.getStatus("connectToZet230"),
            "connectToPiCamera": statuses.getStatus("connectToPiCamera"),
            "connectToUART": statuses.getStatus("connectToUART"),

            "writeFromZet230": statuses.getStatus("writeFromZet230"),
            "writeFromPiCamera":statuses.getStatus("writeFromPiCamera"),
            "writeFromUART":statuses.getStatus("writeFromUART")}
    return jsonify(data)

@app.route('/stream_data')
def stream_data():
    def generate():
        while True:

            # Logic to fetch real-time data
            data = "Real-time data: " + str(time.time())
            print("data: {}\n\n".format(data))
            yield "data: {}\n\n".format(data)
            time.sleep(1)  # Update every second
    return Response(generate(), content_type='text/event-stream')

@app.route('/stream_data1')
def stream_data1():
    def generate():
        while True:
            data = {"connectToZet230": statuses.getStatus("connectToZet230"),
                    "connectToPiCamera": statuses.getStatus("connectToPiCamera"),
                    "connectToUART": statuses.getStatus("connectToUART"),

                    "writeFromZet230": statuses.getStatus("writeFromZet230"),
                    "writeFromPiCamera": statuses.getStatus("writeFromPiCamera"),
                    "writeFromUART": statuses.getStatus("writeFromUART")}
            str_data = ''
            for item in data:
                str_data += item
                str_data += ':'
                str_data += str(data[item])
                str_data += ';'
            # Logic to fetch real-time data
            # print("data: "+str_data+"\n\n")
            yield "data: "+str_data+"\n\n"
            time.sleep(1)  # Update every second
    return Response(generate(), content_type='text/event-stream')


@app.route('/video_feed_picamera_imp')
def video_feed_picamera_imp():
    #time.sleep(1)
    global imp_cam_flag
    if imp_cam_flag:
        return (Response(imp_cam.generate_frames(),
                     mimetype='multipart/x-mixed-replace; boundary=frame'))  # , mimetype='multipart/x-mixed-replace; boundary=frame
    else:
        return (Response(generate_frames(),
                     mimetype='multipart/x-mixed-replace; boundary=frame')) 
@app.route('/video_feed_picamera_fly')
def video_feed_picamera_fly():
    #time.sleep(1)
    global fly_cam_flag
    if fly_cam_flag:
        return (Response(fly_cam.generate_frames(),
                     mimetype='multipart/x-mixed-replace; boundary=frame'))
    else:
        return (Response(generate_frames(),
                     mimetype='multipart/x-mixed-replace; boundary=frame')) 

@app.route('/scripts/<path:filename>')
def serve_static(filename):
    return send_from_directory("scripts/", filename)




@app.route('/')
def index():
    #if not statuses.getStatus("connectToZet230"):
    #    try:
    #        zet230.connect()
            
    #    except:
    #+        pass
    return render_template('index.html', sync_mode=socket_.async_mode)

@socket_.on('mode1', namespace='/test')
def mode1():
    mode_on()

@socket_.on('mode2', namespace='/test')
def mode2():
    mode_off()
    

    
@socket_.on('start1', namespace='/test')
def start1():
    start()

def start():
    print('start1 запущен')
    # try:
    # zet230.connect_function_to_start_read(lambda: emit('successfullyStart', {'message': 'ZET230 начал запись'}))
    # zet230.connect_function_to_start_read(lambda: print("проверка callbak"))
    statuses.setStatus("writeFromZet230","Wait")
    while 1:
        zet230.connect()
    
        try:
            zet230.startReadADC(FolderPath + '/zet230')
            break
        except ConnectionError:
            zet230.disconnect()
            time.sleep(2)
    #    time.sleep(2)
    #    zet230.recconect()
    #    zet230.startReadADC('zet230')
    #except AttributeError:
    #    time.sleep(2)
    #    zet230.recconect()
    #    zet230.startReadADC('zet230')
    #except TimeoutError:
    #    time.sleep(2)
    #    zet230.recconect()
    #    zet230.startReadADC('zet230')

    #camera.start_recording(FolderPath + '/camera')
    uart.start_read(FolderPath+"/uart")
    global imp_cam_flag
    global fly_cam_flag
    if imp_cam_flag:
        imp_cam.pi_camera_start(FolderPath + '/imp_cam')
    if fly_cam_flag:
        fly_cam.pi_camera_start(FolderPath + '/fly_cam')
    #disconnect()




@socket_.on('stop1', namespace='/test')
def stop1():
    stop()
def stop():
    print('stop1 запущен')
    # try:
    statuses.setStatus("writeFromZet230","Wait")
    # zet230.connect_function_to_stop_read(lambda: emit('successfullyStop', {'message': 'ZET230 закончил передачу данных'}))
    # zet230.connect_function_to_stop_read(lambda: print("проверка callbak"))


    zet230.stopReadADC()
    #camera.stop_recording()
    uart.stop_read()
    if imp_cam_flag:
        imp_cam.pi_camera_stop()
    if fly_cam_flag:
        fly_cam.pi_camera_stop()
    time.sleep(1)
    disconnect()
    # except Exception as ex:
    #     print(ex)

# @app.route('/start')
# def start():
#     zet230.startReadADC('тест')
#     path = os.path.abspath(os.path.dirname(__file__))
#
#
#     print("Начинаем!")
#     print(path + '/' + str(datetime.datetime.now()) + '.h264')
#     return (index('Запись идет'))

@socket_.on('start10', namespace='/test')
def start10():
    start()
    time.sleep(10)
    stop()

#@app.route('/stop')
#def stop():
#    zet230.stopReadADC()

#    print("Заканчиваем!")
#    return (index())


def getReadableByteSize(num, suffix='B') -> str:
    for unit in ['', 'K', 'M', 'G', 'T', 'P', 'E', 'Z']:
        if abs(num) < 1024.0:
            return "%3.1f%s%s" % (num, unit, suffix)
        num /= 1024.0
    return "%.1f%s%s" % (num, 'Y', suffix)

def getTimeStampString(tSec: float) -> str:
    tObj = dt.datetime.fromtimestamp(tSec)
    tStr = dt.datetime.strftime(tObj, '%H:%M:%S %d-%m-%Y')
    return tStr

def getIconClassForFilename(fName):
    fileExt = Path(fName).suffix
    fileExt = fileExt[1:] if fileExt.startswith(".") else fileExt
    fileTypes = ["h264","DAT"]
    fileIconClass = f"bi bi-filetype-{fileExt}" if fileExt in fileTypes else "bi bi-file-earmark"
    return fileIconClass
def endswith(string:str, endstr:str):
    if string.split('.')[-1] == endstr:
        
        #print(string, ": ", "True")
        return True
    #print(string, ": ", "False")
    return False

@app.route('/delete_all_files')
def delete_all_files():
    #FolderPath = r"/home/pi/PythonProjects/Server"
    global FolderPath
    path = FolderPath
    #print("os.listdir(path): ", os.listdir(path))
    for item in os.listdir(path):
        if endswith(item,"DAT") or endswith(item, "avi") or endswith(item, "bin")or endswith(item, "h264"):
            removepath = path+r'/'+item
            os.remove(removepath)
            print(removepath)
  
    return redirect('/reports')

@app.route('/download_all_files')
def download_all_files():
    import shutil
    path = os.path.dirname(os.path.realpath(__file__))
    shutil.make_archive("results", 'zip', path)
    send_file(path+"/results.zip")
    time.sleep(1)
    #os.remove(path+"/results.zip")
    return redirect('/reports')
    pass


@app.route('/question_delete')
def question_delete():
    return render_template('question_delete.html')

def fObjFromScan(x):
    fileStat = x.stat()
    # return file information for rendering
    return {'name': x.name,
            'fIcon': "bi bi-folder-fill" if os.path.isdir(x.path) else getIconClassForFilename(x.name),
            'relPath': os.path.relpath(x.path, FolderPath).replace("\\", "/"),
            'mTime': getTimeStampString(fileStat.st_mtime),
            'size': getReadableByteSize(fileStat.st_size)}


# route handler

@app.route('/reports/', defaults={'reqPath': ''})
@app.route('/reports/<path:reqPath>')
def getFiles(reqPath = ""):
    # Join the base and the requested path
    # could have done os.path.join, but safe_join ensures that files are not fetched from parent folders of the base folder
    absPath = werkzeug.utils.safe_join(FolderPath, reqPath)

    # Return 404 if path doesn't exist
    if not os.path.exists(absPath):
        return abort(404)

    # Check if path is a file and serve
    if os.path.isfile(absPath):
        return send_file(absPath)

    # Show directory contents

    fileObjs = [fObjFromScan(x) for x in os.scandir(absPath)]
    fileObjs = list(filter(lambda x: x['name'].endswith(".DAT") or x['name'].endswith(".avi")or x['name'].endswith(".bin")or x['name'].endswith(".h264") , fileObjs))
    fileObjs = sorted(fileObjs, key = lambda x: x['mTime'][:8],reverse = True)
    fileObjs = sorted(fileObjs, key = lambda x: x['mTime'][9:],reverse = True)
    # get parent directory url
    parentFolderPath = os.path.relpath(
        Path(absPath).parents[0], FolderPath).replace("\\", "/")
    return render_template('files.html.j2', data={'files': fileObjs,
                                                 'parentFolder': parentFolderPath})




if __name__ == '__main__':
    #from waitress import serve
    #serve(app, host="0.0.0.0", port=8080)
    #print(os.path.dirname(os.path.abspath(__file__)))
    app.run(host='0.0.0.0', port=8080, debug=False, threaded=True)
    # app.run(host='0.0.0.0', port=5000)
