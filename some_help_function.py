import socket

from global_variables import zet230IP, commandPort, ADC_Port, CAP_Port


def checkNullByteArray(byteStr: bytes) -> bool:
    """
    This function checks if a byte string is null or not.

    Args:
        byteStr (bytes): The byte string to be checked.

    Returns:
        bool: True if the byte string is null, False otherwise.
    """
    # Check if the length of byteStr is not 1024
    if not len(byteStr) == 1024:
        return False

    # Check if byteStr is an empty string
    if byteStr == b'':
        return True

    # Iterate over each byte in byteStr
    for i in range(len(byteStr)):
        # If any byte is not 0, the byte string is not null
        if byteStr[i] != 0:
            return False

    # If all bytes are 0, the byte string is null
    return True


def ones(n):
    w = 0
    while (n):
        w += 1
        n &= n - 1
    return w


def connect_to_command_socket() -> socket.socket | None:
    command_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    command_socket.settimeout(10)
    try:
        command_socket.connect((zet230IP, commandPort))
    except TimeoutError:
        print("Не удалось подключиться к командному порту ZET230")
        return None

    command_socket.recv(1024)
    return command_socket


def connect_to_adc_socket() -> socket.socket:
    adc_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    adc_socket.settimeout(10)
    adc_socket.connect((zet230IP, ADC_Port))
    adc_socket.recv(1024)
    return adc_socket


def connect_to_cap_socket() -> socket.socket:
    cap_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    cap_socket.connect((zet230IP, CAP_Port))
    cap_socket.recv(1024)
    return cap_socket
