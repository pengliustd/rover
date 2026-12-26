"""C header for the MCU firmware, generated from the same contract as the PCB."""
from g0 import AF,GPIO,MCU,PART,check
from interconnect import BAUD

# STM32G0B1, voltage range 1. AHB, APB and the shared FDCAN divider all /1.
HSE=25_000_000
PLL_M,PLL_N,PLL_R,PLL_Q=5,48,4,5
VCO=HSE//PLL_M*PLL_N
CLOCK=VCO//PLL_R
USB_CLOCK=VCO//PLL_Q
RATES=(("125K",125000,60),("250K",250000,60),("500K",500000,60),
       ("1M",1000000,60),("DATA_2M",2000000,30),("DATA_5M",5000000,12))

def timing(rate,tq):
    """HAL prescaler, seg1, seg2. Nominal 80%, data phase 76.67% or 75%."""
    if (rate,tq) not in {(r,t) for _,r,t in RATES}:
        raise ValueError("unsupported FDCAN timing")
    prescaler,rest=divmod(CLOCK,rate*tq)
    if rest or not prescaler: raise ValueError("no exact divider")
    seg2=tq//5 if tq==60 else tq//4
    return prescaler,tq-1-seg2,seg2

def render(c):
    check(MCU,AF)
    rows=[]
    for n,s in sorted(MCU.items()):
        pin,net=s.split()
        if net in AF: f,af=AF[net]
        elif net in GPIO: f,af=GPIO[net],-1
        else: continue
        rows.append(f'  X({net.removeprefix("M_"):<11},{pin[1]},{pin[2:]:>3},{af:>3}, "{f}", {n})')
    can=c.get("can") or {}
    enc=c.get("encoder") or {}
    bus=can.get("bus",1)
    if type(bus) is not int or bus not in (1,2): raise ValueError("STM32G0B1 supports CAN bus 1 or 2")
    out=[f"/* {PART}. Generated from skills/rover-eda/scripts. Change the contract and rebuild.",
        "   Pin and clock plan only. The firmware has not been ported or run yet. */","#pragma once","",f'#define ROVER_MODE_{c["mode"].upper()} 1',
        f'#define ROVER_WHEEL_DIAMETER_MM {c["wheel_mm"]}',f'#define ROVER_TRACK_MM {c["track_mm"]}',f'#define ROVER_RATED_WHEEL_RPM {c["rated_wheel_rpm"]}',f'#define ROVER_ENCODER_CPR_X4 {enc.get("counts_per_rev",0)}',
        f'#define ROVER_PWM_HZ {c.get("pwm_hz",16000)}',f'#define ROVER_CAN_BUS {bus}',
        f'#define ROVER_HOST_UART_BAUD {BAUD} /* J1 pin 3 TX, pin 5 RX. 3.3 V 8N1. */',
        f'#define ROVER_CAN_NODES {{{", ".join(map(str,can.get("nodes",[1,2,3,4])))}}}   /* FL FR RL RR */',"",
        "/* HSE crystal, VOS range 1, AHB/APB /1. USB from PLLQ. FDCAN from PCLK1 /1. */",
        f"#define ROVER_HSE_HZ {HSE}",f"#define ROVER_PLL_M {PLL_M}",f"#define ROVER_PLL_N {PLL_N}",
        f"#define ROVER_PLL_R {PLL_R}",f"#define ROVER_PLL_Q {PLL_Q}",f"#define ROVER_SYSCLK_HZ {CLOCK}",
        f"#define ROVER_USB_HZ {USB_CLOCK}",f"#define ROVER_FDCAN_KERNEL_HZ {CLOCK}",""]
    for label,rate,tq in RATES:
        p,a,b=timing(rate,tq)
        sjw=min(4,b-1)
        out.append(f"#define ROVER_FDCAN_{label} {{{p}, {a}, {b}, {sjw}}}   /* HAL prescaler, seg1, seg2, sjw */")
    out+=["","/* Configure VDDIO2 and clear the UCPD1 pull-down on PB15 before enabling PWM.",
          "   Check UCPD2 pull-downs on PD0/PD1 before enabling application FDCAN1.",
          "   J4 ROM maintenance uses AN5405 FD+BRS 250k/1M, independent of application timing.",
          "   JP4 open in normal service. PE12 stays released until the local enable checks pass.",
          "   X(name, port, pin, alternate function or -1, function, LQFP100 pin) */","#define ROVER_PINS(X) \\"," \\\n".join(rows),""]
    return "\n".join(out)
