import ast
import json
import socket
import threading
import time
from http.client import HTTPConnection
from unittest.mock import patch
import pathlib
import sys
import shutil
import struct
import tempfile
import unittest
import zipfile

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[2]))
import rover
from drive import Monitor, targets, axes, encode, decode
from console import simulate, csv_data, Session, server, take45
from subtitles import render
from compare_power import compare
from inspect_eda import compare as net_compare
from boards import board

class Scenarios(unittest.TestCase):
    def setUp(self):
        self.c=rover.read(rover.BENCH)

    def test_1_requirements_and_limits(self):
        self.assertGreater(len(rover.assess({})["questions"]),10)
        a=rover.assess(self.c)
        self.assertFalse(a["issues"] or a["questions"])
        self.assertEqual(a["calculated"]["with_debug_cny"],1073)
        self.assertAlmostEqual(a["calculated"]["wheel_rpm"],152.79,places=2)
        with self.assertRaises(ValueError):
            rover.preflight(self.c,False)
        rover.preflight(self.c,True)
        self.c["confirmed"]=True
        rover.preflight(self.c,False)
        self.c.update(transient_v=42,shunt_mohm=2)
        self.assertGreaterEqual(len(rover.assess(self.c)["issues"]),3)

    def test_2_mechanics_and_exports(self):
        for wifi,name in [(False,"Core"),(True,"Dock")]:
            facts=rover.verify(rover.PROJECT,wifi)
            self.assertGreater(facts["traces"],0)
            report=rover.read(rover.PROJECT/(name+"-drc.json"))
            self.assertEqual(report["pcb_state"],"passed")
            self.assertFalse(report["mismatches"] or report["sch_drc"])
            self.assertEqual(facts["pins"],report["pins"])
            with zipfile.ZipFile(rover.PROJECT/"REVIEW_ONLY"/(name+"-DRAFT.zip")) as z:
                self.assertIsNone(z.testzip())
                self.assertEqual(z.read("Drill_NPTH_Through.DRL").count(b"X"),4)
            parts={p.ref:dict(value=p.value,footprint=p.package,
                pins={str(i):n for i,(_,n) in enumerate(p.pins,1)}) for p in board(wifi)[2]}
            self.assertEqual(net_compare(parts,wifi),[])
            parts["J1"]["pins"]["2"]="HOST_RX"
            self.assertTrue(net_compare(parts,wifi))
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d)/"copy"
            shutil.copytree(rover.PROJECT,root)
            pcb=root/"Core/pcb/Core.epcb2"
            pcb.write_text(pcb.read_text(encoding="utf8").replace('"padNet":"SH_N"','"padNet":"SH_P"'),encoding="utf8")
            with self.assertRaisesRegex(ValueError,"PAD_NET"):
                rover.verify(root,False)
            with self.assertRaises(ValueError):
                rover.build(root,self.c,True)

    def test_3_can_missing_node(self):
        self.assertEqual(encode("can",2,-123),(0x202,struct.pack("<h",-1230)))
        self.assertEqual(decode("can",(0x184,struct.pack("<hhH",250,1250,3))),(4,25,1.25,3))
        row=simulate(1000,0,0,0,24,"RR",Monitor(),[0]*4,"can")
        self.assertEqual(row["flags"],["NO_RPM_RR"])
        self.assertFalse(row["still"])
        self.c["mode"]="can"
        self.assertTrue(any("MD10C" in e for e in rover.assess(self.c)["issues"]))
        self.c["driver"]="bench-v1 CAN fixture"
        self.assertFalse(rover.assess(self.c)["issues"])
        self.c["can"]["nodes"]=[1,2,2,3]
        self.assertTrue(rover.assess(self.c)["issues"])

    def test_4_serial(self):
        self.assertEqual(encode("uart",1,-12),b"V,1,-120\n")
        self.assertEqual(decode("uart",b"F,4,-240,750,0\n"),(4,-24,.75,0))
        self.c["mode"]="uart"
        self.c["driver"]="bench-v1 UART fixture"
        self.assertFalse(rover.assess(self.c)["issues"])
        self.c["uart"]["level_v"]=5
        self.assertTrue(rover.assess(self.c)["issues"])
        with self.assertRaises(ValueError):
            decode("uart",b"V,1,-120\n")

    def test_5_pwm_and_encoder(self):
        self.assertEqual(encode("pwm",3,-100),(1,32768))
        self.assertIn("P01",rover.assess(self.c)["notes"][0])
        del self.c["encoder"]
        self.assertIn("P02",rover.assess(self.c)["issues"][0])
        r=targets(0,1)
        self.assertEqual(r[0],-r[1])
        self.assertEqual(r[:2],r[2:])
        self.assertLessEqual(max(map(abs,targets(2,3))),200)
        self.assertEqual(targets(0,0),[0]*4)

    def test_6_imu(self):
        self.assertEqual(axes([1,2,3],[2,-1,3]),[2,-1,3])
        with self.assertRaises(ValueError):
            axes([1,2,3],[1,-1,3])
        for turn in (-1,1):
            d=simulate(500,.6,turn,0,0,"",Monitor(),[0]*4,"pwm")
            self.assertGreater(turn*d["gyro"][2],0)
            self.assertGreater(d["acc"][0],0)

    def test_7_power(self):
        mon=Monitor()
        def measure(t,w):
            return mon.sample(t,[0]*4,[0,0,9.81],[0]*3,24,w/24,0,[0]*4)
        rows=[measure(t,24) for t in range(0,1600,100)]
        self.assertEqual(rows[-1]["edges"],["+IDLE_POWER"])
        self.assertAlmostEqual(rows[-1]["wh"],.01)
        self.assertIn("IDLE_POWER",measure(1600,13)["flags"])
        self.assertEqual(measure(1700,7)["edges"],["-IDLE_POWER"])
        self.assertIn("SAMPLE_GAP",measure(2400,7)["flags"])
        with tempfile.TemporaryDirectory() as d:
            f=pathlib.Path(d)/"run.csv"
            f.write_bytes(csv_data([dict(r,mode="pwm",source="sim",armed=False,
                       motor_a=[None]*4,fault=[None]*4) for r in rows]))
            m=pathlib.Path(d)/"ref.csv"
            m.write_text("ms,v,a,w,wh\n"+"".join(f"{t},24,1,24,{10+t/150000}\n" for t in range(0,1600,100)))
            self.assertAlmostEqual(compare(f,m),0)
            with self.assertRaises(ValueError):
                compare(f,m,5000)

    def test_control_timeout_and_limits(self):
        row=simulate(1000,1,0,401,0,"",Monitor(),[0]*4,"can")
        self.assertEqual(row["target"],[0]*4)
        self.assertIn("CMD_TIMEOUT",row["flags"])
        for v in (float("nan"),2):
            with self.assertRaises(ValueError):
                Session().command(dict(v=v,w=0))

    def test_micropython_source(self):
        files=list(rover.FIRMWARE.glob("*.py"))
        self.assertTrue(files)
        for f in files:
            ast.parse(f.read_text(encoding="utf-8"))

    def test_bridge_stream(self):
        session=Session("bench")
        row=simulate(200,0,0,0,0,"",Monitor(),[0]*4,"can")
        raw=json.dumps(row).encode()+b"\n"
        pc,peer=socket.socketpair()
        peer.settimeout(2)
        with pc,peer,patch("console.socket.create_connection",return_value=pc):
            session.command({"v":.2,"w":-.3})
            thread=threading.Thread(target=session.receive,daemon=True)
            thread.start()
            self.assertEqual(json.loads(peer.recv(64)),[.2,-.3])
            peer.sendall(b"partial\n"+raw[:5])
            peer.sendall(raw[5:])
            for _ in range(100):
                if session.rows:
                    break
                time.sleep(.01)
            self.assertEqual(session.state()["data"]["source"],"bridge")
            self.assertEqual(session.state()["data"]["ms"],200)
            session.closed.set()
            thread.join(2)
            self.assertFalse(thread.is_alive())

    def test_recording_is_offline(self):
        with self.assertRaises(ValueError):
            Session("device",take=True)
        mon=Monitor()
        hist=[0]*4
        edges=[]
        for ms in range(0,45000,100):
            v,w,load,drop,mode=take45(ms/1000)
            row=simulate(ms,v,w,0,load,drop,mon,hist,mode)
            edges.extend(row["edges"])
        self.assertEqual(edges,["+NO_RPM_RR","-NO_RPM_RR","+IDLE_POWER","-IDLE_POWER"])

    def test_output_paths(self):
        for arg in ("A0","hardware/A0","output/hardware/A0",rover.PROJECT):
            self.assertEqual(rover.hardware_dir(arg),rover.PROJECT)
        for arg in ("output/../skills",rover.SKILLS,"../../unintended"):
            with self.assertRaises(ValueError):
                rover.hardware_dir(arg)
        folder=rover.OUTPUT/"media"
        tracks=render((folder/"分镜.md").read_text(encoding="utf8"))
        self.assertEqual(set(tracks),{"15","45","90"})
        for length,data in tracks.items():
            self.assertEqual((folder/f"rover-{length}s.srt").read_text(encoding="utf8"),data)

    def test_csv_export(self):
        session=Session(take=True)
        session.push(simulate(100,0,0,0,0,"",Monitor(),[0]*4,"can"))
        with tempfile.TemporaryDirectory() as d:
            logs=pathlib.Path(d)/"logs"
            with server(0,session,logs) as http:
                worker=threading.Thread(target=http.serve_forever,daemon=True)
                worker.start()
                host=f"127.0.0.1:{http.server_port}"
                client=HTTPConnection(host,timeout=3)
                try:
                    client.request("POST","/export")
                    refused=client.getresponse()
                    refused.read()
                    self.assertEqual(refused.status,403)
                    self.assertFalse(logs.exists())
                    for _ in range(2):
                        client.request("POST","/export",headers={"Origin":"http://"+host,"X-Rover":"1"})
                        res=client.getresponse()
                        self.assertEqual(res.status,200)
                        info=json.loads(res.read())
                        self.assertEqual(info["rows"],1)
                        self.assertEqual((logs/info["file"]).read_bytes(),csv_data(session.rows))
                    self.assertEqual(len(list(logs.glob("*.csv"))),2)
                finally:
                    client.close()
                    http.shutdown()
                    worker.join(2)
