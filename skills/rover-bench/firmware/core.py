"""MicroPython / Pico A0. Deploy as main.py alongside drive.py for bench tests."""
from machine import Pin, PWM, I2C, UART, SPI, WDT
import time
import json
import struct
from drive import targets, encode, decode, axes, Monitor

from settings import MODE, NODES, CPR_X4, DIAMETER, TRACK, LIMIT, PWM_HZ, UART_BAUD

ARMED = False  # Set only after verifying unloaded, isolated bench setup and external stop.
SIGNS = (1,1,1,1)
MOUNT = (1,2,3)

class CAN:
    """MCP2515 at 8 MHz, 500 kbit/s, 75% point, polled standard frames."""
    def __init__(self):
        self.cs=Pin(22,Pin.OUT,value=1)
        self.spi=SPI(1,baudrate=2000000,polarity=0,phase=0,sck=Pin(26),mosi=Pin(27),miso=Pin(28))
        self.io(b"\xc0")
        time.sleep_ms(10)
        self.io(b"\x02\x28\x01\x91\x00")
        self.io(b"\x02\x60\x64")
        self.io(b"\x02\x70\x60")
        self.io(b"\x02\x0f\x08")  # one-shot
        time.sleep_ms(5)
        if self.read(0x0e)&0xe0:
            raise OSError("CAN mode")

    def io(self,data,n=0):
        self.cs(0)
        try:
            self.spi.write(data)
            if n:
                return self.spi.read(n)
        finally:
            self.cs(1)

    def read(self,reg):
        return self.io(bytes((3,reg)),1)[0]

    def send(self,frame):
        ident,data=frame
        for _ in range(20):
            if not self.read(0x30)&8:
                self.io(bytes((2,0x31,ident>>3,(ident&7)<<5,0,0,len(data)))+data)
                self.io(b"\x81")
                return
            time.sleep_us(50)
        raise OSError("CAN busy")

    def poll(self):
        flags=self.read(0x2c)
        for bit,addr in [(1,0x61),(2,0x71)]:
            if flags&bit:
                d=self.io(bytes((3,addr)),13)
                self.io(bytes((5,0x2c,bit,0)))
                if not d[1]&8 and d[4]==6:
                    yield ((d[0]<<3)|(d[1]>>5),d[5:11])

class Sensors:
    def __init__(self):
        self.bus=I2C(1,sda=Pin(18),scl=Pin(19),freq=400000)
        read=self.bus.readfrom_mem
        if read(0x6a,0x0f,1)!=b"\x69" or read(0x40,0xfe,2)!=b"TI":
            raise OSError("Check LSM6DS3 / INA226")
        self.bus.writeto_mem(0x6a,0x10,b"\x40\x40\x44")
        self.bus.writeto_mem(0x40,0,b"\x41\x27")

    def sample(self):
        read=self.bus.readfrom_mem
        raw=struct.unpack("<hhhhhh",read(0x6a,0x22,12))
        gyro=axes([round(v*.00875,3) for v in raw[:3]],MOUNT)
        acc=axes([round(v*.000061*9.80665,3) for v in raw[3:]],MOUNT)
        shunt=struct.unpack(">h",read(0x40,1,2))[0]
        if shunt in (-32768,32767):
            raise ValueError("shunt saturated")
        volts=struct.unpack(">H",read(0x40,2,2))[0]*.00125
        return acc,gyro,volts,shunt*.0025  # 2.5 uV / 1 mOhm

def encoder(a,b):
    # Accumulate rising A edges. CPR_X4 is the post-gearbox quadrature count.
    count=[0]
    def hit(pin):
        count[0]=(count[0]+(1 if b() else -1))&0xffff
    a.irq(handler=hit,trigger=Pin.IRQ_RISING)
    return (a,b,count)

def run():
    host=UART(0,115200,tx=Pin(0),rx=Pin(1),timeout=0,txbuf=1024)
    pwm=[PWM(Pin(i),freq=PWM_HZ,duty_u16=0) for i in (2,4,6,8)]
    direction=[Pin(i,Pin.OUT,value=0) for i in (3,5,7,9)]
    sensors=Sensors()
    enc=[encoder(Pin(i,Pin.IN,Pin.PULL_UP),Pin(i+1,Pin.IN,Pin.PULL_UP)) for i in (10,12,14,16)] if MODE=="pwm" and CPR_X4 else []
    can=CAN() if MODE=="can" else None
    serial=UART(1,UART_BAUD,tx=Pin(20),rx=Pin(21),timeout=0) if MODE=="uart" else None
    monitor=Monitor()
    cmd=(0,0)
    ms=0
    last=time.ticks_ms()
    last_cmd=-1000
    last_send=last_sample=0
    feedback=[None]*4
    counts=[0]*4
    incoming=responses=b""
    wdt=WDT(timeout=1500)
    try:
        while True:
            now=time.ticks_ms()
            ms+=time.ticks_diff(now,last)
            last=now
            incoming+=host.read(256) or b""
            while b"\n" in incoming:
                line,incoming=incoming.split(b"\n",1)
                try:
                    v,w=json.loads(line)
                    if abs(v)<=1.2 and abs(w)<=3:
                        cmd=(v,w) if ARMED else (0,0)
                        last_cmd=ms
                except (TypeError,ValueError):
                    pass
            if len(incoming)>120:
                incoming=b""
            age=ms-last_cmd
            goal=targets(cmd[0],cmd[1],DIAMETER,TRACK,LIMIT) if age<=400 else [0]*4
            if serial:
                responses+=serial.read(256) or b""
                *frames,responses=responses.split(b"\n")
                if len(responses)>128:
                    responses=b""
            else:
                frames=can.poll() if can else ()
            for frame in frames:
                try:
                    node,r,amps,fault=decode(MODE,frame)
                    i=NODES.index(node)
                    feedback[i]=(ms,r*SIGNS[i],amps,fault)
                except (ValueError,UnicodeError):
                    pass
            if ARMED and ms-last_send>=50:
                for i,r in enumerate(goal):
                    packet=encode(MODE,NODES[i],r*SIGNS[i],LIMIT)
                    if can:
                        can.send(packet)
                    elif serial:
                        serial.write(packet)
                    else:
                        sign,duty=packet
                        if direction[i]()!=sign:
                            pwm[i].duty_u16(0)
                            direction[i](sign)
                        else:
                            pwm[i].duty_u16(duty)
                last_send=ms
            if ms-last_sample>=100:
                dt=ms-last_sample
                for i,(_,_,counter) in enumerate(enc):
                    current=counter[0]
                    ticks=((current-counts[i]+32768)&65535)-32768
                    counts[i]=current
                    feedback[i]=(ms,round(SIGNS[i]*ticks*240000/(CPR_X4*dt),2),None,None)
                valid=[v if v and ms-v[0]<=300 else None for v in feedback]
                rpm=[v[1] if v else None for v in valid]
                row=monitor.sample(ms,rpm,*sensors.sample(),age,goal)
                row.update(mode=MODE,armed=ARMED,motor_a=[v[2] if v else None for v in valid],
                           fault=[v[3] if v else None for v in valid])
                host.write(json.dumps(row)+"\n")
                last_sample=ms
            wdt.feed()
            time.sleep_ms(1)
    finally:
        for pin in pwm:
            pin.duty_u16(0)
            pin.deinit()

if __name__=="__main__":
    run()
