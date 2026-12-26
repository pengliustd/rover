import ast
import csv
import json
import os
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
from collections import Counter

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[2]))
import rover
from drive import Monitor, targets, axes, encode, decode
from console import simulate, csv_data, Session, server, take45
from subtitles import render
from compare_power import compare
import inspect_eda as eda
from inspect_eda import compare as net_compare
import boards
import header
from copper import strengthen
from geometry import audit,placement
from router import Board

class Scenarios(unittest.TestCase):
    def setUp(self):
        self.c=rover.read(rover.BENCH)

    def test_eda_client_selection(self):
        for name in ("detect-easyeda-cli.ps1","detect-easyeda-cli.sh"):
            self.assertTrue((eda.DETECTOR/name).is_file())
        ready=dict(ok=True,ambiguous=False,warnings=[],executable="C:/eda/lceda-pro.exe",
                   selected=dict(cliCapable=True,probeError=""))
        broken=dict(selected=dict(cliCapable=False,probeError="exit 3"))
        self.addCleanup(eda.executable.cache_clear)
        with patch.dict(os.environ):
            os.environ.pop("ROVER_EDA",None)
            for change,problem in [({},None),(dict(ok=False),"未找到"),
                                   (dict(ambiguous=True),"ROVER_EDA"),(broken,"exit 3")]:
                eda.executable.cache_clear()
                with patch.object(eda,"detect",return_value={**ready,**change}):
                    if problem:
                        with self.assertRaisesRegex(RuntimeError,problem):
                            eda.executable()
                    else:
                        self.assertEqual(eda.executable(),ready["executable"])
            eda.executable.cache_clear()
            os.environ["ROVER_EDA"]="D:/other/easyeda-pro.exe"
            self.assertEqual(eda.executable(),"D:/other/easyeda-pro.exe")

    def test_1_requirements_and_limits(self):
        self.assertGreater(len(rover.assess({})["questions"]),10)
        a=rover.assess(self.c)
        self.assertFalse(a["issues"] or a["questions"])
        self.assertEqual(a["calculated"]["with_debug_cny"],1232)
        self.assertAlmostEqual(a["calculated"]["wheel_rpm"],152.79,places=2)
        with self.assertRaises(ValueError):
            rover.preflight(self.c,False)
        rover.preflight(self.c,True)
        self.c["confirmed"]=True
        rover.preflight(self.c,False)
        self.c.update(transient_v=42,shunt_mohm=2)
        self.assertGreaterEqual(len(rover.assess(self.c)["issues"]),3)

    def test_2_mechanics_and_exports(self):
        for name,d in boards.boards().items():
            parts={p.ref:dict(value=p.value,footprint=p.package,
                pins={str(i):n for i,(_,n) in enumerate(p.pins,1)}) for p in d["board"][2]}
            self.assertEqual(net_compare(parts,d["board"][2]),[])
            parts["J1"]["pins"]["2"]="HOST_RX"
            self.assertTrue(net_compare(parts,d["board"][2]))

    def test_native_review_files(self):
        import readback
        folder=rover.PROJECT/"REVIEW_ONLY"
        for name,d in boards.boards().items():
            report_path=rover.PROJECT/(name+"-drc.json")
            if not report_path.exists():
                self.skipTest("本地重建后尚未运行 check --preview --fill")
            report=rover.read(report_path)
            self.assertEqual(report["pcb_state"],"passed")
            self.assertFalse(report["mismatches"] or report["ratlines"] or report["failures"])
            self.assertEqual(report["copper_layers"],[1,15,16,2])
            expected=d["board"][2]
            self.assertEqual(report["models"],sum(p.fit for p in expected))
            if "step_parts" not in report:
                self.skipTest("当前报告没有装配导出，需 check --preview")
            self.assertEqual(report["step_parts"],report["models"])
            archive=(folder/(name+"-DRAFT.zip")).read_bytes()
            pos=(folder/(name+"-DRAFT.tsv")).read_bytes()
            result=eda.manufacturing(archive,pos,expected,len(boards.saved(name)["vias"]),4+len(d["npth"]))
            self.assertEqual(result["placements"],len(expected))
            self.assertTrue((folder/(name+"-3D.png")).read_bytes().startswith(b"\x89PNG"))
            src=readback.docs(rover.PROJECT/name/"pcb"/(name+".epcb2"))
            rows=next(r["rows"] for r in src if r["kind"]=="PCB")
            fills={json.loads(k)[1] for (t,k),v in rows.items() if t=="POURED" and v["pourFill"]}
            if fills:
                self.assertEqual(fills,{k for t,k in rows if t=="POUR"})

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
        for arg in ("hardware","output/hardware",rover.PROJECT):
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

class Hardware(unittest.TestCase):
    def test_contract_keeps_the_mechanical_interface(self):
        size,holes,parts=boards.core()
        self.assertEqual((size,holes,boards.HOST,boards.HEADER),((100,76),[(5,5),(95,5),(5,71),(95,71)],("LINK_5V","GND","HOST_TX","GND","HOST_RX"),(50,5)))
        self.assertEqual(boards.dock()[:2],((132,76),holes))
        for name,d in boards.boards().items():
            pins=Counter(n for p in d["board"][2] for _,n in p.pins if n)
            self.assertFalse([n for n,k in pins.items() if k<2],name)
            self.assertFalse(placement(*d["board"],boards.extent),name)
            self.assertTrue(boards.saved(name)["lines"])
        by={p.ref:dict(p.pins) for p in parts}
        self.assertFalse({"U9","J6","JP3"} & by.keys())
        self.assertFalse([n for p in parts for _,n in p.pins if n.startswith(("CAN3","VCAP","BOOT0"))])
        for i in (1,2):
            self.assertEqual([by[f"U{6+i}"][k] for k in ("TXD","RXD","CANH","CANL","VCC","VIO")],
                             [f"CAN{i}_TX",f"CAN{i}_RX",f"CAN{i}_H",f"CAN{i}_L","5V","3V3"])
            h,l,term=f"CAN{i}_H",f"CAN{i}_L",f"TERM{i}"
            self.assertEqual(by[f"J{3+i}"],{"CANH":h,"CANL":l,"GND":"GND"})
            self.assertEqual(by[f"D{1+i}"],{"K1":h,"K2":l,"A":"GND"})
            self.assertEqual(by[f"JP{i}"],{"1":h,"2":term})
            self.assertEqual(by[f"R{15+i}"],{"1":term,"2":l})
            self.assertEqual(next(p.value.split()[0] for p in parts if p.ref==f"R{15+i}"),"120R")
        self.assertEqual([by["U6"][k] for k in ("IN+","IN-","VBUS")],["SH_P","SH_N","VBUS_F"])

    def test_pinout_matches_package_and_firmware(self):
        with (rover.PROJECT/"Core-pinout.csv").open(encoding="utf-8-sig",newline="") as f:
            pins=list(csv.DictReader(f))
        self.assertEqual([int(r["Pin"]) for r in pins],list(range(1,101)))
        package=next(p for p in boards.core()[2] if p.ref=="U1")
        self.assertEqual([(r["Pad"],r["Net"]) for r in pins],package.pins)
        for r in pins:
            if r["Net"] in header.AF:
                self.assertEqual((r["Function"],int(r["AF"])),header.AF[r["Net"]])
            else:
                self.assertFalse(r["AF"])

    def test_supply_options_cannot_short_the_rails(self):
        parts={p.ref:p for p in boards.core()[2]}
        for r,spare in (("R27","SB1"),("R29","SB2")):
            (_,_,shared,x,y,*_),(_,_,rail,u,v,*_)=boards.pads(parts[r])
            (_,_,other,s,t,*_),=boards.pads(parts[spare])
            self.assertEqual((rail,other),("3V3","5V"))              # fitted on the side that harms nothing
            self.assertNotIn(shared,("3V3","5V"))
            self.assertAlmostEqual(abs(y-t),abs(y-v),delta=.05)       # one resistor, one shared pad, either side
            self.assertTrue(x==u==s and (t-y)*(v-y)<0)

    def test_changed_layout_rejects_saved_copper(self):
        before=boards.fingerprint("Dock")
        with patch.object(boards,"DOCK_SIZE",(133,76)):
            self.assertNotEqual(boards.fingerprint("Dock"),before)
            with self.assertRaisesRegex(ValueError,"route"):
                boards.saved("Dock")

    def test_emitted_files(self):
        for name in ("Core","Dock"):
            facts=rover.reread(rover.PROJECT,name)
            self.assertTrue(all(p["islands"]==1 for p in facts["planes"].values()))
            self.assertEqual(facts["split_crossings"],[])
        def broken(change):
            with tempfile.TemporaryDirectory() as d:
                root=pathlib.Path(d)
                shutil.copytree(rover.PROJECT/"Dock",root/"Dock")
                f=root/"Dock/pcb/Dock.epcb2"
                rows=f.read_text(encoding="utf8").split("\n")
                f.write_text("\n".join(change(rows)),encoding="utf8",newline="\n")
                with self.assertRaises(ValueError) as e:
                    rover.reread(root,"Dock")
                return str(e.exception)
        def first(rows,*keys):
            return next(i for i,r in enumerate(rows) if all(k in r for k in keys))
        def swap(rows):
            i=first(rows,'"PAD_NET"','"padNet":"HOST_TX"'); rows[i]=rows[i].replace("HOST_TX","HOST_RX"); return rows
        def cut(rows):
            del rows[first(rows,'"type":"LINE"','"netName":"P_TX"')]; return rows
        def bridge(rows):
            i=first(rows,'"type":"LINE"','"netName":"HOST_TX"'); rows[i]=rows[i].replace('"netName":"HOST_TX"','"netName":"HOST_RX"'); return rows
        self.assertIn("J1",broken(swap))
        self.assertIn("open",broken(cut))
        self.assertIn("clearance",broken(bridge))

    def test_router_output_passes_the_independent_audit(self):
        def chip(ref,x,y,angle,a,b):
            return boards.Part(ref,"x","C0603",(x,y),angle,[("1",a),("2",b)])
        parts=[chip("C1",4,4,0,"A","GND"),chip("C2",14,4,0,"B","A"),chip("C3",9,9,90,"B","GND"),chip("C4",9,3,90,"C","GND"),chip("C5",14,9,0,"C","GND")]
        size=(18,12)
        zones=[(15,"GND",[(.5,.5),(17.5,.5),(17.5,11.5),(.5,11.5)])]
        b=Board(size,[],parts,boards.pads,zones,[],[],[],[])
        self.assertEqual(b.run({"GND"},log=False),([],[]))
        lines,vias=b.copper()
        lines,vias,_=strengthen(size,[],parts,boards.pads,[],zones,lines,vias,([],[]),{"GND"},{},5)
        self.assertEqual(audit(size,[],parts,boards.pads,lines,vias,zones)[0],[])
        self.assertTrue(audit(size,[],parts,boards.pads,lines[1:]+[("A",1,4,4,14,9,.2)],vias,zones)[0])

    def test_header_matches_the_board(self):
        nets={s.split()[1] for s in boards.MCU.values()}
        plain={"GND","3V3","3V3A","XIN","XOUT","NRST"}
        self.assertEqual(nets-plain,set(header.AF)|set(header.GPIO))
        for rate,tq in ((125000,60),(500000,60),(1000000,60),(2000000,30),(5000000,12)):
            p,a,b=header.timing(rate,tq)
            self.assertEqual(header.CLOCK,rate*p*(1+a+b))
            self.assertTrue(.74<=(1+a)/(1+a+b)<=.81)
        with self.assertRaises(ValueError):
            header.timing(3000000,16)
        self.assertEqual((rover.PROJECT/"rover.h").read_text(encoding="utf8"),header.render(rover.read(rover.PROJECT/"profile.json")))

    def test_selection_knows_the_platform(self):
        c=rover.read(rover.BENCH)
        rover.preflight(c,True)
        c["encoder"]["level_v"]=5
        self.assertFalse(rover.assess(c)["issues"])
        c.update(mode="can",driver="bench-v1 CAN fixture")
        c["can"]["bitrate"]=1000000
        c["can"]["bus"]=3
        self.assertTrue(rover.assess(c)["issues"])
        c["can"]["bus"]=2
        self.assertFalse(rover.assess(c)["issues"])
        c["can"]["data_bitrate"]=3000000
        self.assertTrue(rover.assess(c)["issues"])
        c["platform"]="unknown"
        with self.assertRaises(ValueError):
            rover.preflight(c,False)
