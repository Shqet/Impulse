dict = {
    "connectToZet230" : "False",
    "connectToPiCamera" : "False",
    "connectToUART" : "False",
    "writeFromZet230" : "False",
    "writeFromPiCamera" : "False",
    "writeFromUART" : "False"
}

def setStatus(statusName:str, statusValue:str):
    dict[statusName] = statusValue

def getStatus(statusName:str):
    return dict[statusName]

def getStatusesStr():
    data = {"connectToZet230": getStatus("connectToZet230"),
            "connectToPiCamera": getStatus("connectToPiCamera"),
            "connectToUART": getStatus("connectToUART"),

            "writeFromZet230": getStatus("writeFromZet230"),
            "writeFromPiCamera": getStatus("writeFromPiCamera"),
            "writeFromUART": getStatus("writeFromUART")}
    str_data = ''
    for item in data:
        str_data += item
        str_data += ':'
        str_data += str(data[item])
        str_data += ';'
    return str_data