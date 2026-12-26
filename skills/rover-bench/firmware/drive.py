"""Rover simulator and bench protocol reference. Time is monotonic ms.

No hardware I/O. STM32G0B1 peripheral drivers still need to be implemented.
"""
import math
import struct

WHEELS = ("FL","FR","RL","RR")

def targets(v,w,diameter=.15,track=.41,limit=200):
    left=(v-w*track/2)*60/(math.pi*diameter)
    right=(v+w*track/2)*60/(math.pi*diameter)
    factor=limit/max(limit,abs(left),abs(right))
    return [round(x*factor,2) for x in (left,right,left,right)]

def encode(mode,node,rpm,limit=200):
    # Bench-v1 only. Direction is signed, velocity in 0.1 rpm.
    if mode=="can":
        return 0x200+node,struct.pack("<h",round(rpm*10))
    if mode=="uart":
        return ("V,%d,%d\n"%(node,round(rpm*10))).encode()
    if mode=="pwm":
        return int(rpm<0),round(min(1,abs(rpm)/limit)*65535)
    raise ValueError("mode")

def decode(mode,packet):
    if mode=="can":
        ident,data=packet
        node=ident-0x180
        rpm,ma,fault=struct.unpack("<hhH",data)
    elif mode=="uart":
        tag,*data=packet.decode().strip().split(",")
        if tag!="F":
            raise ValueError("frame")
        node,rpm,ma,fault=map(int,data)
    else:
        raise ValueError("protocol")
    if not 1<=node<=127 or not 0<=fault<=65535:
        raise ValueError("node/status")
    return node,rpm/10,ma/1000,fault

def axes(raw,mapping):
    if sorted(abs(i) for i in mapping)!=[1,2,3]:
        raise ValueError("axes")
    return [raw[abs(i)-1]*(1 if i>0 else -1) for i in mapping]

class Monitor:
    def __init__(self):
        self.last_ms=None
        self.energy=0.
        self.high_since=None
        self.active=set()
        self.last_power=0
        self.lost_ms=0

    def sample(self,ms,rpm,acc,gyro,volts,amps,age,goal):
        dt=0 if self.last_ms is None else ms-self.last_ms
        if dt<0:
            raise ValueError("time reversed")
        watts=volts*amps
        flags=set()
        if dt>500:
            self.lost_ms+=dt
            self.high_since=None
            flags.add("SAMPLE_GAP")
        else:
            self.energy+=(watts+self.last_power)*.5*dt/3600000
        self.last_ms=ms
        self.last_power=watts
        if age>400:
            flags.add("CMD_TIMEOUT")
        for i,v in enumerate(rpm):
            if v is None:
                flags.add("NO_RPM_"+WHEELS[i])
        still=(all(v is not None and abs(v)<2 for v in rpm)
               and max(map(abs,gyro))<3 and abs(math.sqrt(sum(a*a for a in acc))-9.81)<.5)
        if still and watts>15:
            if self.high_since is None:
                self.high_since=ms
            if ms-self.high_since>=1500:
                flags.add("IDLE_POWER")
        else:
            self.high_since=None
            if still and watts>=12 and "IDLE_POWER" in self.active:
                flags.add("IDLE_POWER")
        edges=["+"+s for s in sorted(flags-self.active)]+["-"+s for s in sorted(self.active-flags)]
        self.active=flags
        return dict(ms=ms,rpm=rpm,target=goal,acc=acc,gyro=gyro,v=volts,a=amps,
                    w=round(watts,4),wh=round(self.energy,7),age_ms=age,still=still,
                    flags=sorted(flags),edges=edges,gap_ms=self.lost_ms)
