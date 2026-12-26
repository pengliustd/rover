"""MicroPython Pico W. On an isolated lab network, forward one TCP client to UART0."""
import network
import socket
import time
import select
from machine import UART,Pin
from wifi_local import SSID, PASSWORD

uart=UART(0,115200,tx=Pin(0),rx=Pin(1),rxbuf=4096,timeout=0)
net=network.WLAN(network.STA_IF)
net.active(True)
net.connect(SSID,PASSWORD)
while not net.isconnected():
    time.sleep_ms(200)
print(net.ifconfig()[0])
server=socket.socket()
server.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
server.bind((net.ifconfig()[0],8766))
server.listen(1)
while True:
    client,_=server.accept()
    client.settimeout(.25)
    poll=select.poll()
    poll.register(client,select.POLLIN)
    uart.read()
    try:
        while True:
            if poll.poll(5):
                data=client.recv(128)
                if not data:
                    break
                uart.write(data)
            if uart.any():
                client.write(uart.read(1024))
    except OSError:
        pass
    finally:
        uart.write(b"\n[0,0]\n")
        client.close()
