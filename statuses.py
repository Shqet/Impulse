import threading


_statuses = {
    "connectToZet230": "False",
    "connectToPiCamera": "False",
    "connectToUART": "False",
    "writeFromZet230": "False",
    "writeFromPiCamera": "False",
    "writeFromUART": "False",
}
_lock = threading.Lock()


def setStatus(statusName: str, statusValue: str):
    with _lock:
        _statuses[statusName] = statusValue


def getStatus(statusName: str):
    with _lock:
        return _statuses[statusName]


def getStatuses():
    with _lock:
        return _statuses.copy()


def getStatusesStr():
    return "".join(f"{name}:{value};" for name, value in getStatuses().items())
