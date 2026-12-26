"""Entirely in-memory J4 ROM update checks. Fixtures are not executable firmware."""
import argparse
import contextlib
import io
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

SKILLS=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(SKILLS/"rover-bench/scripts"))
sys.path.insert(0,str(SKILLS/"rover-eda/scripts"))
import boards
import can_update as update
import g0


def fixture(size=2065,sp=0x20020000,reset=0x080000c1):
    image=bytearray((i%251 for i in range(size)))
    struct.pack_into("<4I",image,0,sp,reset,0x080000c3,0x080000c5)
    return bytes(image)


class ROMUpdate(unittest.TestCase):
    def test_boot_pin_and_rom_fdcan_path(self):
        parts={p.ref:p for p in boards.core()[2]}
        self.assertEqual(parts["U1"].value,"STM32G0B1VET6")
        for pin,pair in {74:("PA14","SWCLK"),78:("PD0","CAN1_RX"),79:("PD1","CAN1_TX"),
                         45:("PE12","MOTOR_EN_N"),47:("PE14","PWM_OE_N")}.items():
            self.assertEqual(parts["U1"].pins[pin-1],pair)
        for direction in ("RX","TX"):
            self.assertEqual(g0.AF["CAN1_"+direction],("FDCAN1_"+direction,3))
        for ref,value,nets in (("JP4","ROM BOOT","3V3 BOOT_REQ"),("R36","1k","BOOT_REQ SWCLK"),
                               ("R37","4k7","CAN2_TX 3V3"),("R38","10k","IMU_CS 3V3"),
                               ("R19","10k","PWM_OE_N 3V3"),("J4","CAN1","CAN1_H CAN1_L GND"),
                               ("U7","TJA1051T/3","CAN1_TX GND 5V CAN1_RX 3V3 CAN1_L CAN1_H GND")):
            part=parts[ref]
            self.assertEqual((part.fit,part.value,[n for _,n in part.pins]),(True,value,nets.split()),ref)
        report=update.simulate(fixture())
        self.assertEqual(report["nominal_bps"],20_000_000//(1+63+16))
        self.assertEqual(report["data_bps"],20_000_000//(1+15+4))

    def test_vector_sanity_and_memory_limits(self):
        self.assertEqual(update.validate(fixture()),(0x20020000,0x080000c1))
        for sp in (0x20000000,0x20020004,0x20024000,0x20024008):
            with self.subTest(sp=sp),self.assertRaisesRegex(ValueError,"MSP"):
                update.validate(fixture(sp=sp))
        update.validate(fixture(sp=0x20024000),144)
        for entry in (0x08000001,0x080000c0,0x08001001,0x20000009,0xffffffff):
            with self.subTest(entry=entry),self.assertRaisesRegex(ValueError,"Reset"):
                update.validate(fixture(reset=entry))
        for image in (b"",b"\xff"*1024,b"\x00"*(update.FLASH+1),fixture()[:192]+b"\xff\xff"):
            with self.assertRaises(ValueError):
                update.validate(image)

    def test_command_boundaries_and_tail(self):
        image=fixture()
        items=list(update.commands(image))
        self.assertEqual(items[0][0],bytes.fromhex("08000100ff"))
        self.assertEqual(items[-1],(bytes.fromhex("080000003f"),(image[:64],)))
        self.assertEqual(items[-2][0],bytes.fromhex("08000040bf"))
        self.assertEqual(items[-3],(bytes.fromhex("080008003f"),(image[-17:]+b"\xff"*47,)))
        r=update.simulate(image)
        self.assertEqual((r["pages"],r["simulated_data_frames"],r["pad_bytes"]),(2,33,47))
        self.assertFalse(r["hardware_access"])
        self.assertEqual(r["readback_file"],"not_supplied")
        for size,bank2 in [(256,False),(256*1024,False),(256*1024+1,True),(512*1024,True)]:
            r=update.simulate(fixture(size))
            self.assertEqual(r["touches_bank2"],bank2)
            self.assertEqual(r["pages"],(size+2047)//2048)

    def test_aborted_incomplete_and_repeated_writes(self):
        data=fixture(515)
        for frame in (0,4,8):
            with self.subTest(frame=frame),self.assertRaisesRegex(ValueError,"中断"):
                update.simulate(data,interrupt_at=frame)
        items=list(update.commands(data))
        for broken in (items[:-1],items[1:],items[::-1],items[:1]+items,
                       [(bytes.fromhex("0807fff0ff"),items[0][1])]+items[1:],
                       [(items[0][0],items[0][1][:-1])]+items[1:]):
            with patch.object(update,"commands",return_value=broken),self.assertRaises(ValueError):
                update.simulate(data)

    def test_readback_length_bytes_and_page_padding(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/"input.bin"
            g=Path(tmp)/"readback.bin"
            data=fixture()
            f.write_bytes(data)
            with self.assertRaisesRegex(ValueError,"不同文件"):
                update.preflight(f,f)
            for actual in (data,data+b"\xff"*(4096-len(data))):
                g.write_bytes(actual)
                self.assertEqual(update.preflight(f,g)["compared_bytes"],len(actual))
            for bad,message in ((data[:-1],"长度"),(data[:320]+b"\xff"+data[321:],"0x08000140"),
                                (data+bytes(4096-len(data)),"0x08000811")):
                g.write_bytes(bad)
                with self.assertRaisesRegex(ValueError,message):
                    update.preflight(f,g)

    def test_report_is_optional_scoped_and_non_overwriting(self):
        parser=argparse.ArgumentParser()
        update.register(parser.add_subparsers(required=True))
        with tempfile.TemporaryDirectory() as tmp,contextlib.redirect_stdout(io.StringIO()):
            root=Path(tmp)
            image=root/"image.bin"
            image.write_bytes(fixture())
            report=root/"output/logs/can.json"
            args=parser.parse_args(["can-check",str(image),"--report",str(report)])
            with patch.object(update,"OUTPUT",root/"output"):
                update.run(args)
                self.assertEqual(json.loads(report.read_text(encoding="utf8"))["mode"],"offline_only")
                with self.assertRaises(FileExistsError):
                    update.run(args)
                args.report=root/"skills/test.json"
                with self.assertRaisesRegex(ValueError,"output"):
                    update.run(args)
            self.assertEqual(image.read_bytes(),fixture())
