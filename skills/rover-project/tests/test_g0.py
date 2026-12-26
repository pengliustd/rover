"""Pin, clock and timer regressions for the STM32G0B1VET6 core."""
import re
import sys
import unittest
from math import dist
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import rover
import boards
import g0
import header
import solve


class G0B1(unittest.TestCase):
    def test_power_caps_and_local_signals(self):
        parts={p.ref:p for p in boards.core()[2]}
        pads={ref:list(boards.pads(p)) for ref,p in parts.items()}
        for pin,ref,bulk,value in ((13,"C9","C14","4.7uF"),(64,"C11","C12","4.7uF"),
                                   (12,"C18","C17","1uF"),(11,"C10",None,None)):
            supply=pads["U1"][pin-1]
            self.assertLess(dist(supply[3:5],pads[ref][0][3:5]),3.5,ref)
            for r,v in ((ref,"100nF"),(bulk,value)):
                if r:
                    self.assertEqual(parts[r].value,v)
                    self.assertEqual([n for _,n in parts[r].pins],[supply[2],"GND"])
        self.assertEqual(parts["FB1"].pins,[("1","3V3"),("2","3V3A")])
        self.assertEqual(parts["FB1"].value,"0R")
        copper=boards.saved("Core")
        local={"XIN","XOUT","USB_DM","USB_DP","3V3A","CAN1_H","CAN1_L","CAN2_H","CAN2_L"}
        for net in local:
            self.assertEqual({z for n,z,*_ in copper["lines"] if n==net},{1},net)
        self.assertFalse(local.intersection(n for n,*_ in copper["vias"]))

    def test_hand_copper_rejects_short_before_routing(self):
        for name,d in boards.boards().items():
            self.assertEqual(solve.fixed_copper_errors(name,d),[])
            tracks,vias=d["hand"]
            _,layer,width,pts=tracks[0]
            wrong=d|{"hand":([*tracks,("WRONG",layer,width,pts)],vias)}
            self.assertIn("clearance",{x[0] for x in solve.fixed_copper_errors(name,wrong)})

    def test_package_power_reset_and_debug(self):
        u1=next(p for p in boards.core()[2] if p.ref=="U1")
        self.assertEqual((u1.value,u1.package,u1.lcsc),("STM32G0B1VET6","LQFP100","C2829192"))
        self.assertEqual(len(u1.pins),100)
        self.assertEqual(set(g0.MCU)|set(g0.FREE),set(range(1,101)))
        self.assertFalse(set(g0.MCU)&set(g0.FREE))
        for i,(pin,net) in enumerate(u1.pins,1):
            self.assertEqual(pin,g0.PINS[i])
            self.assertEqual(net,g0.NETS.get(i,""))
        for i,expected in {11:"VBAT 3V3",12:"VREF+ 3V3A",13:"VDD 3V3",14:"VSS GND",
                           15:"PF0 XIN",16:"PF1 XOUT",17:"PF2 NRST",25:"PA0 ADC_5V",
                           63:"VSS GND",64:"VDDIO2 3V3",70:"PA11 USB_DM",71:"PA12 USB_DP",
                           73:"PA13 SWDIO",74:"PA14 SWCLK"}.items():
            self.assertEqual(g0.MCU[i],expected)
        self.assertNotIn("BOOT0",g0.NETS.values())
        self.assertNotIn("VCAP",g0.PINS.values())

    def test_alternate_functions_and_encoder_pairs(self):
        g0.check()
        self.assertEqual(len(g0.AF),27)
        for n,port in (("CAN1","FDCAN1"),("CAN2","FDCAN2"),
                       ("M_HOST","USART1"),("M_UA","USART6"),("M_UB","USART3")):
            for direction in ("TX","RX"):
                self.assertEqual(g0.AF[f"{n}_{direction}"][0],f"{port}_{direction}")
        for wheel,timer in (("FL",4),("RL",3),("FR",2),("RR",1)):
            for ch,phase in enumerate("AB",1):
                self.assertEqual(g0.AF[f"M_ENC_{wheel}_{phase}"][0],f"TIM{timer}_CH{ch}")
        self.assertEqual(g0.AF["M_PWM_RR"],("TIM15_CH2",5))
        self.assertEqual(g0.MCU[54],"PB15 M_PWM_RR")
        self.assertEqual(g0.MCU[49],"PB10 MOTOR_EN_N")
        self.assertEqual(g0.MCU[50],"PB11 PWM_OE_N")
        for bad in ({70:"PA11 CAN1_RX"},{64:"VDDIO2 GND"},{74:"PA14 BOOT0"}):
            with self.assertRaises(ValueError):
                g0.check(mcu=g0.MCU|bad)
        for bad in ({"CAN2_RX":("FDCAN2_RX",9)},{"M_PWM_RR":("TIM1_CH1",2)}):
            with self.assertRaises(ValueError):
                g0.check(af=g0.AF|bad)

    def test_pll_usb_pwm_and_can_dividers(self):
        self.assertEqual(header.HSE*header.PLL_N,header.VCO*header.PLL_M)
        self.assertEqual(header.VCO,header.CLOCK*header.PLL_R)
        self.assertEqual(header.VCO,header.USB_CLOCK*header.PLL_Q)
        self.assertEqual((header.CLOCK,header.USB_CLOCK),(60_000_000,48_000_000))
        self.assertEqual(divmod(header.CLOCK,16000),(3750,0))
        c=rover.read(rover.BENCH)
        h=header.render(c)
        self.assertEqual(h.count("\n  X("),len(g0.AF)+len(g0.GPIO))
        self.assertNotIn("FDCAN3",h)
        for label,rate,tq in header.RATES:
            values=re.search(rf"#define ROVER_FDCAN_{label} \{{([\d, ]+)\}}",h)
            p,a,b,sjw=map(int,values.group(1).split(","))
            self.assertEqual(header.CLOCK,rate*p*(a+b+1))
            self.assertEqual(a+b+1,tq)
            self.assertTrue(1<=sjw<b)
            self.assertTrue(.75<=(1+a)/tq<=.8)
            if rate>1000000:
                self.assertTrue(1<=a<=32 and b<=16 and p<=32)
        for bus in (1,2):
            self.assertIn(f"#define ROVER_CAN_BUS {bus}\n",header.render(c|{"can":{"bus":bus}}))
        self.assertIn("#define ROVER_CAN_BUS 1\n",header.render(c|{"can":{}}))
        for bus in (True,0,3):
            with self.assertRaises(ValueError):
                header.render(c|{"can":{"bus":bus}})
