"""Rover layout regressions. Exercise the emitted PCB in a disposable project."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import rover
import boards
import project
import readback
from geometry import audit


class FourLayerReadback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work=tempfile.TemporaryDirectory()
        cls.addClassCleanup(work.cleanup)
        root=Path(work.name)
        project.generate(root,"Dock")
        cls.path=root/"Dock/pcb/Dock.epcb2"
        cls.original=cls.path.read_text(encoding="utf8").splitlines()
        cls.design=boards.boards()["Dock"]

    def change(self,kind,select,edit,reason):
        rows=self.original.copy()
        for i,line in enumerate(rows):
            h,v=line.removesuffix("|").split("||",1)
            head=json.loads(h)
            if head["type"]!=kind: continue
            value=json.loads(v)
            if not select(head,value): continue
            if edit is None:
                del rows[i]
            else:
                edit(value)
                rows[i]=h+"||"+json.dumps(value)+"|"
            break
        else:
            self.fail(f"找不到要模拟的 {kind} 故障")
        self.path.write_text("\n".join(rows)+"\n",encoding="utf8",newline="\n")
        with self.assertRaisesRegex(ValueError,reason):
            readback.pcbread(self.path,"Dock",self.design)

    def test_four_enabled_layers_and_stack(self):
        for name,d in boards.boards().items():
            path=rover.PROJECT/name/"pcb"/(name+".epcb2")
            *_,zones,holes,kinds,stack=readback.pcbread(path,name,d)
            self.assertEqual(stack,[1,15,16,2])
            expected=[(1,"GND"),(15,"GND"),(16,"3V3"),(2,"GND")]
            if name=="Core": expected.append((16,"5V"))
            self.assertCountEqual([(z,n) for z,n,_ in zones],expected)
            self.assertIn("ELLIPSE",kinds.values())
            self.assertEqual(len(holes),4)

    def test_hidden_or_damaged_stack(self):
        self.change("LAYER",lambda h,v:v["layerId"]==15,lambda v:v.update(use=False),"四层")
        layer=lambda i:lambda h,v:json.loads(h["id"])[1]==i
        self.change("LAYER_PHYS",layer(16),None,"四层")
        self.change("LAYER_PHYS",layer(15),lambda v:v.update(zIndex=9),"四层")
        self.change("LAYER_PHYS",layer(362),lambda v:v.update(thickness=0),"厚度")

    def test_mounting_holes_and_board_outline(self):
        self.change("PAD",lambda h,v:not v["plated"],lambda v:v["hole"].update(width=75),"安装孔")
        self.change("POLY",lambda h,v:v["polyType"]=="BOARD_OUTLINE",lambda v:v.update(locked=False),"板框")
        self.change("PAD",lambda h,v:v["plated"] and v["hole"],lambda v:v["hole"].update(width=74),"焊环")

    def test_missing_or_changed_pour(self):
        self.change("POUR",lambda h,v:v["layerId"]==1,None,"铺铜")
        self.change("POUR",lambda h,v:v["layerId"]==16,lambda v:v.update(netName="GND"),"铺铜")
        self.change("POUR",lambda h,v:v["layerId"]==15,lambda v:v["path"][0].pop(),"铺铜")
        self.change("LINE",lambda h,v:True,lambda v:v.update(layerId=15),"走线")

    def test_antenna_restriction(self):
        self.change("REGION",lambda h,v:v["layerId"]==16,None,"禁布区")
        self.change("REGION",lambda h,v:v["layerId"]==2,lambda v:v.update(prohibitType=["VIA"]),"禁布区")
        bad,_=audit((132,76),[],[],None,[],[("GND",116,25)],[],regions=boards.REGIONS["Dock"])
        self.assertEqual({e[2] for e in bad if e[0]=="keepout"},{1,2,15,16})


class CopperGeometry(unittest.TestCase):
    def test_l4_split_crossings_are_connected_signal_runs(self):
        zones=[(16,"3V3",[(0,0),(4,0),(4,8),(0,8)]),(16,"5V",[(5,0),(9,0),(9,8),(5,8)])]
        lines=[("DIAG",2,1,1,8,7,.2),("TOP",1,1,1,8,7,.2),("5V",2,1,3,8,3,.2),
               ("BEND",2,1,1,4.5,1,.2),("BEND",2,4.5,1,8,4.5,.2),
               ("SEPARATE",2,1,4,3,4,.2),("SEPARATE",2,6,4,8,4,.2),
               ("TANGENT",2,1,4,5,8,.2),("EDGE",2,1,0,8,0,.2)]
        self.assertEqual(readback.split_crossings(lines,zones,{"5V"}),["BEND","DIAG"])
        self.assertEqual(readback.split_crossings(lines,zones[:1],{"5V"}),[])

    def test_round_pads_do_not_connect_at_empty_corners(self):
        # Both tracks stop inside the bounding box. Only the second one touches copper.
        def check(kind,w,h):
            pads=[("1","","RUN",10,8,1,1,0),("2","","RUN",5,5,w,h,1)]
            def faults(x,y):
                bad,_=audit((15,15),[],[SimpleNamespace(ref="J")],lambda p:pads,
                            [("RUN",1,10,8,x,y,.2)],[],[],pad_types={"J.1":"RECT","J.2":kind})
                return {b[0] for b in bad}
            self.assertIn("open",faults(5+w/2-.06,5+h/2-.06))
            self.assertFalse(faults(5,5))
        check("ELLIPSE",1.7,1.7)
        check("OVAL",1.7,2)
        check("OVAL",2,1.7)

    def test_actual_via_ring_and_floating_via(self):
        bad,_=audit((10,10),[],[],None,[],[("GND",4,4,.5,.61)],[])
        self.assertEqual({b[0] for b in bad},{"via size","floating via"})

    def test_split_plane(self):
        pads=[("1","","GND",3,5,1.7,1.7,1),("2","","GND",9,5,1.7,1.7,1)]
        zone=[(15,"GND",[(1,4),(11,4),(11,6),(1,6)])]
        args=((12,10),[],[SimpleNamespace(ref="J")],lambda p:pads,[],[],zone)
        self.assertFalse(audit(*args)[0])
        bad,_=audit(*args,npth=[(6,5,2.5)])
        self.assertEqual({b[0] for b in bad},{"plane islands","open"})
