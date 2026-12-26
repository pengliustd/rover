"""The same 1:1 cable must work from any of the four Dock ports to Core J1."""
import csv
from dataclasses import replace
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import rover
import boards
import dock
import interconnect as link

class Interconnect(unittest.TestCase):
    def test_editor_resave_preserves_schematic_geometry(self):
        import readback
        src=dict(yAxisDirection="up",y=-37,startY=2,endY=5,dotY1=1,dotY2=9,
                 referY=3,centerY=-2,points=[{"x":1,"y":-4}])
        normal=readback.sheet_coordinates(src)
        self.assertEqual(normal,dict(y=37,startY=-2,endY=-5,dotY1=-1,dotY2=-9,
                                     referY=-3,centerY=2,points=[{"x":1,"y":4}]))
        self.assertEqual(src["points"][0]["y"],-4)
        self.assertEqual(readback.sheet_coordinates(normal),normal)

    def test_endpoints_match_firmware_and_harness(self):
        self.assertEqual(tuple(dock.PINS),link.PORTS)
        self.assertEqual((dock.BAUD,dock.BASE_PORT),(link.BAUD,8766))
        rows=link.wiring()
        self.assertEqual(len(rows),20)
        self.assertEqual(len({r[2] for r in rows if r[1] in (1,3,5)}),12)
        with (rover.PROJECT/"JST-harness.csv").open(encoding="utf-8-sig",newline="") as f:
            actual=list(csv.reader(f))[1:]
        self.assertEqual(actual,[[str(x) for x in r] for r in rows])
        self.assertNotIn('HDR4',{p.package for d in boards.boards().values() for p in d['board'][2]})

    def test_mirror_shared_tx_power_bypass_and_usb_backfeed_rejected(self):
        for ref,num,wrong in (("J2",3,"HOST_TX"),("J3",1,"BUS5"),("U9",3,"P_TX"),
                              ("F1",2,"PORT2_5V"),("U1",40,"BUS5"),("D6",1,"BUS5")):
            with self.subTest(ref=ref,num=num):
                parts=boards.dock()[2]
                p=next(p for p in parts if p.ref==ref)
                p.pins[num-1]=(p.pins[num-1][0],wrong)
                with self.assertRaises(ValueError):
                    link.wiring(dock=parts)
        parts=boards.core()[2]
        p=next(p for p in parts if p.ref=="J1")
        parts[parts.index(p)]=replace(p,pins=p.pins[::-1])
        with self.assertRaises(ValueError):
            link.wiring(core=parts)

    def test_uart_and_power_limits(self):
        data=link.budget()
        self.assertFalse(data["fail"])
        self.assertEqual(data["total"],16000)
        self.assertAlmostEqual(data["load"],4000/11520)
        self.assertAlmostEqual(data["amps"],1.54)
        self.assertAlmostEqual(data["volts"],4.773375)
        for bad in (dict(ma=400),dict(length=.5),dict(source=4.75),dict(hz=30),dict(size=900)):
            self.assertTrue(link.budget(**bad)["fail"])
        for bad in (dict(count=5),dict(count=0),dict(source=float("nan")),dict(ma=-1)):
            with self.assertRaises(ValueError):
                link.budget(**bad)

    def test_external_power_trace_widths(self):
        for net,minimum in (("BUS5",1.0),("VIN5",1.8),("VSYS",.4)):
            # North of D5 the only BUS5 branch is the high-impedance TP5 measurement stub.
            widths=[w for n,z,x,y,u,v,w in boards.saved("Dock")["lines"]
                    if n==net and (net!="BUS5" or min(y,v)<=35)]
            self.assertTrue(widths)
            self.assertGreaterEqual(min(widths),minimum,net)
        self.assertTrue(any(n=="BUS5" and w>=1.6 and abs(x-u)>75
                            for n,z,x,y,u,v,w in boards.saved("Dock")["lines"]))
        self.assertEqual({n for n,z,x,y,u,v,w in boards.saved("Dock")["lines"]
                          if n.startswith("PORT") and w>=.9 and abs(y-v)>17},
                         {f"PORT{i}_5V" for i in range(1,5)})
