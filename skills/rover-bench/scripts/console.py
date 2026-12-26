"""Local dashboard and TCP/UART client. Only explicit --bridge opens a device connection."""
import csv
import io
import json
import math
import socket
import time
from datetime import datetime
import threading
from collections import deque
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from drive import targets, Monitor, WHEELS

def bridge_address(address):
    """Plain IPv4 or hostname uses J1. An explicit TCP port selects J1 through J4."""
    host,sep,port=address.partition(":")
    if not host or any(c.isspace() for c in host) or (sep and port not in ("8766","8767","8768","8769")):
        raise ValueError("调试底板地址应为 IP 或 IP:8766 至 IP:8769。")
    return host,int(port) if sep else 8766

def simulate(ms,v,w,age,load,drop,mon,prev,mode):
    goal=targets(v,w) if age<=400 else [0]*4
    rpm=[round(x+(r-x)*.38,2) for r,x in zip(goal,prev)]
    speed=sum(rpm)*math.pi*.15/240
    yaw=(rpm[1]-rpm[0])*math.pi*.15/60/.41
    acc=[round((sum(rpm)-sum(prev))*math.pi*.15/24,3),round(speed*yaw,3),9.807]
    gyro=[0.,0.,round(math.degrees(yaw),2)]
    prev[:]=rpm
    volts=round(24+.03*math.sin(ms/700),3)
    amps=round((7.2+load+sum(abs(r) for r in rpm)*.095)/volts,4)
    if drop in WHEELS:
        rpm[WHEELS.index(drop)]=None
    row=mon.sample(ms,rpm,acc,gyro,volts,amps,age,goal)
    row.update(mode=mode,armed=False,motor_a=[None if r is None or mode=="pwm" else round(abs(r)*.009,2) for r in rpm],
               fault=[None if r is None or mode=="pwm" else 0 for r in rpm])
    return row

def csv_data(rows):
    out=io.StringIO(newline="")
    w=csv.writer(out)
    w.writerow(["source","mode","ms","v","a","w","wh","age_ms","still","gap_ms","armed"]+
               [f"{k}_{i}" for k in ("target","rpm","motor_a","fault") for i in WHEELS]+
               ["ax","ay","az","gx","gy","gz","flags","edges","dock_port"])
    for d in rows:
        w.writerow([d[k] for k in ("source","mode","ms","v","a","w","wh","age_ms","still","gap_ms","armed")]+
                   [v for k in ("target","rpm","motor_a","fault","acc","gyro") for v in d[k]]+
                   [" ".join(d["flags"])," ".join(d["edges"]),d.get("dock_port","")])
    return out.getvalue().encode("utf-8-sig")

def take45(t):
    """Time in seconds, relative to the beginning of a 45 second loop."""
    if 4<=t<13:
        return .70,(.9 if t>=8 else 0),0,"","can"
    if 13<=t<18:
        return .70,.9,0,"RR","can"
    if 18<=t<21:
        return .40,0,0,"","can"
    return 0,0,24 if 26<=t<34 else 0,"","can"

class Session:
    def __init__(self,bridge=None,take=False):
        if bridge and take:
            raise ValueError("录屏模式只使用模拟数据。")
        self.take=take
        self.start_take=threading.Event()
        self.bridge=bridge
        self.address=bridge_address(bridge) if bridge else None
        self.dock_port="J%d"%(self.address[1]-8765) if self.address else ""
        self.lock=threading.Lock()
        self.rows=deque(maxlen=36000)
        self.events=deque(maxlen=60)
        self.cmd=(0,0,0,"","can",0 if bridge else time.monotonic())
        self.error="等待设备" if bridge else ""
        self.closed=threading.Event()

    def command(self,p):
        v,w=float(p["v"]),float(p["w"])
        load,drop,mode=p.get("load",0),p.get("drop",""),p.get("mode","can")
        if not (abs(v)<=1.2 and abs(w)<=3 and load in (0,24) and drop in ("",*WHEELS)
                and mode in ("can","uart","pwm")):
            raise ValueError("bounds")
        if self.bridge and (load or drop):
            raise ValueError("simulation only")
        with self.lock:
            self.cmd=(v,w,load,drop,mode,time.monotonic())

    def push(self,row):
        row["source"]="bridge" if self.bridge else "sim"
        row["dock_port"]=self.dock_port
        with self.lock:
            self.rows.append(row)
            for edge in row["edges"]:
                self.events.appendleft([row["ms"],edge,row["w"]])
            self.error=""

    def state(self):
        with self.lock:
            return {"live":bool(self.bridge),"dock_port":self.dock_port,"error":self.error,"take":self.take,"events":list(self.events),
                    "data":self.rows[-1] if self.rows else None}

    def loop(self):
        if self.bridge:
            return self.receive()
        if self.take:
            self.start_take.wait()
        mon=Monitor()
        start=time.monotonic()
        prev=[0]*4
        while not self.closed.is_set():
            v,w,load,drop,mode,t=self.cmd
            now=time.monotonic()
            if self.take:
                v,w,load,drop,mode=take45((now-start)%45)
                t=now
            self.push(simulate(round((now-start)*1000),v,w,round((now-t)*1000),
                               load,drop,mon,prev,mode))
            self.closed.wait(.1)

    def receive(self):
        try:
            with socket.create_connection(self.address,3) as sock:
                sock.settimeout(.08)
                buf=b""
                last=time.monotonic()
                sent=0
                while not self.closed.is_set():
                    v,w,_,_,_,t=self.cmd
                    if time.monotonic()-last>1:
                        raise OSError("遥测超时，已断开")
                    if t>sent and time.monotonic()-t<.25:
                        sock.sendall((json.dumps([v,w])+"\n").encode())
                        sent=t
                    try:
                        chunk=sock.recv(4096)
                    except socket.timeout:
                        continue
                    if not chunk:
                        raise OSError("连接关闭或帧过长")
                    buf+=chunk
                    while b"\n" in buf:
                        line,buf=buf.split(b"\n",1)
                        if len(line)>4096:
                            raise OSError("遥测帧过长")
                        try:
                            d=json.loads(line)
                            csv_data([dict(d,source="bridge")])
                            if len(d["rpm"])!=4 or len(d["target"])!=4:
                                raise ValueError()
                        except (KeyError,ValueError,TypeError):
                            continue
                        self.push(d)
                        last=time.monotonic()
                    if len(buf)>4096:
                        raise OSError("遥测帧过长")
        except OSError as e:
            with self.lock:
                self.error=str(e)

def server(port,session,logs):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass

        def reply(self,data,mime):
            self.send_response(200)
            self.send_header("Content-Type",mime+"; charset=utf-8")
            self.send_header("Content-Length",str(len(data)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Frame-Options","DENY")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path=="/":
                self.reply(Path(__file__).with_name("console.html").read_bytes(),"text/html")
            elif self.path=="/state":
                session.start_take.set()
                self.reply(json.dumps(session.state()).encode(),"application/json")
            elif self.path=="/samples.csv":
                with session.lock:
                    rows=list(session.rows)
                self.reply(csv_data(rows),"text/csv")
            else:
                self.send_error(404)

        def do_POST(self):
            host="127.0.0.1:"+str(self.server.server_port)
            if (self.headers.get("Host")!=host or
                self.headers.get("Origin")!="http://"+host or self.headers.get("X-Rover")!="1"):
                self.send_error(403)
                return
            if self.path=="/export":
                with session.lock:
                    rows=list(session.rows)
                if not rows:
                    self.send_error(409)
                    return
                name=datetime.now().strftime("rover-%Y%m%d-%H%M%S-%f.csv")
                try:
                    logs.mkdir(parents=True,exist_ok=True)
                    with (logs/name).open("xb") as f:
                        f.write(csv_data(rows))
                except OSError:
                    self.send_error(500)
                    return
                self.reply(json.dumps({"file":name,"rows":len(rows)}).encode(),"application/json")
                return
            if session.take or self.path!="/cmd":
                self.send_error(403)
                return
            try:
                n=int(self.headers["Content-Length"])
                if not 0<n<=256:
                    raise ValueError()
                session.command(json.loads(self.rfile.read(n)))
            except (ValueError,KeyError,TypeError,OverflowError):
                self.send_error(400)
                return
            self.reply(b"{}","application/json")
    return ThreadingHTTPServer(("127.0.0.1",port),Handler)

def serve(port,bridge,take,logs):
    session=Session(bridge,take)
    with server(port,session,logs) as http:
        print("http://127.0.0.1:%d  "%http.server_port+("设备 "+bridge+" · "+session.dock_port if bridge else "离线模拟"),flush=True)
        threading.Thread(target=session.loop,daemon=True).start()
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            session.closed.set()
