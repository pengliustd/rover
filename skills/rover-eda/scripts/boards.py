"""A0 board contract. Positions and land sizes in mm, top view, +Y up."""
from dataclasses import dataclass

WHEELS = ("FL", "FR", "RL", "RR")
SIZE = (100, 76)
HOLES = [(5, 5), (95, 5), (5, 71), (95, 71)]
HOST = ("GND", "HOST_TX", "HOST_RX", "GND")
DOCK_OFFSET = (0, 0)
HEADER = (50, 5)


@dataclass
class Part:
    ref: str
    value: str
    package: str
    xy: tuple
    pins: list
    locked: bool = False


def pico(wifi):
    # Map by *physical* pad number. GP23,24,25,29 are not on these headers.
    gp = {0: "HOST_RX" if wifi else "HOST_TX", 1: "HOST_TX" if wifi else "HOST_RX"}
    if not wifi:
        for i, w in enumerate(WHEELS):
            gp[2+i*2], gp[3+i*2] = "PWM_"+w, "DIR_"+w
            gp[10+i*2], gp[11+i*2] = "A_"+w, "B_"+w
        gp.update({18:"SDA", 19:"SCL", 20:"MOTOR_TX", 21:"MOTOR_RX",
                   22:"CAN_CS", 26:"SCK", 27:"MOSI", 28:"MISO"})
    layout = [0,1,"GND",2,3,4,5,"GND",6,7,8,9,"GND",10,11,12,13,"GND",
              14,15,16,17,"GND",18,19,20,21,"GND",22,"RUN",26,27,
              "AGND",28,"ADC_REF","3V3","3V3_EN","GND","VSYS","VBUS"]
    pins = []
    for n in layout:
        if isinstance(n, int):
            pins.append((f"GP{n}", gp.get(n, "")))
        else:
            pins.append((n, "GND" if n in ("GND","AGND") else
                         n if not wifi and n in ("3V3","VSYS") else ""))
    return Part("U1", "Pico W" if wifi else "Pico", "PICO40",
                (116, 48) if wifi else (21, 50), pins, True)


def board(wifi=False):
    parts = [pico(wifi)]

    def add(ref, value, package, x, y, names, nets, lock=False):
        pins = list(zip(names.split(), [s if s != "-" else "" for s in nets.split()], strict=True))
        parts.append(Part(ref, value, package, (x,y), pins, lock))

    add("J1", "Socket" if wifi else "Header-down", "HDR4", *HEADER,
        "GND TX_CORE RX_CORE GND", " ".join(HOST), True)
    if wifi:
        return (132,76), [(x+DOCK_OFFSET[0],y+DOCK_OFFSET[1]) for x,y in HOLES], parts
    add("J2","5V regulated","HDR2",17,17,"5V GND","EXT5V GND",True)
    add("D1","SS14","SMA",17,22,"K A","VSYS EXT5V")
    add("J3","Kelvin input","HDR3",89,59,"S+ S- GND","SENSE_P SENSE_N GND", True)
    add("U2","INA226AIDGSR","VSSOP10",75,58,
        "A1 A0 ALERT SDA SCL VS GND VBUS IN- IN+",
        "GND GND - SDA SCL 3V3 GND SENSE_P SH_N SH_P")
    add("U3","LSM6DS3","LGA14",50,39,
        "SA0 SDX SCX INT1 VDDIO GND GND VDD INT2 NC NC CS SCL SDA",
        "GND GND GND - 3V3 GND GND 3V3 - - - 3V3 SCL SDA")
    add("U4","MCP2515-I/SO","SOIC18W",48,60,
        "TXCAN RXCAN CLKOUT TX0RTS TX1RTS TX2RTS OSC2 OSC1 GND RX1BF RX0BF INT SCK SI SO CS RESET VDD",
        "CANTX CANRX - - - - XT2 XT1 GND - - - SCK MOSI MISO CAN_CS RESET 3V3")
    add("U5","SN65HVD230DR","SOIC8",67,39,
        "D GND VCC R VREF CANL CANH RS","CANTX GND 3V3 CANRX - CANL CANH GND")
    add("Y1","8MHz CL12pF","HC49",37,49,"1 2","XT1 XT2")
    add("J4","CAN","HDR3",89,39,"H L GND","CANH CANL GND",True)
    add("J5","UART1 TTL","HDR3",89,26,"TX RX GND","MOTOR_TX MOTOR_RX GND",True)
    add("JP1","TERM","HDR2",80,33,"A B","TERM CANL")
    for i, w in enumerate(WHEELS):
        add("J"+str(6+i), w, "HDR5", 19+20*i, 10,
            "PWM DIR A B GND", f"PWM_{w} DIR_{w} A_{w} B_{w} GND", True)
    def passive(ref, value, x, y, nets):
        add(ref,value,"0603",x,y,"1 2",nets)
    for i,(x,y) in enumerate([(71,53),(46,39),(54,39),(56,65),(61,38)]):
        passive("C"+str(i+1),"100nF",x,y,"3V3 GND")
    for i,(v,x,y,pair) in enumerate([
            ("15pF",34,45,"XT1 GND"),("15pF",40,45,"XT2 GND"),
            ("100nF",83,56,"SH_P SH_N"),("1uF",24,21,"VSYS GND"),
            ("1uF",50,35,"3V3 GND")],6):
        passive("C"+str(i),v,x,y,pair)
    for i,(v,x,y,pair) in enumerate([
            ("10R",82,62,"SENSE_P SH_P"),("10R",82,59,"SENSE_N SH_N"),
            ("4k7",58,47,"3V3 SCL"),("4k7",58,51,"3V3 SDA"),
            ("10k",56,61,"3V3 RESET"),("120R",77,42,"CANH TERM"),
            ("10k",56,57,"3V3 CAN_CS")],1):
        passive("R"+str(i),v,x,y,pair)
    for i,w in enumerate(WHEELS):
        passive("R"+str(i+8),"47k",30+13*i,16,"PWM_"+w+" GND")
    return SIZE, HOLES, parts


def lands(p):
    """Yield x,y,w,h,drill in physical pin-number order."""
    pkg = p.package
    n = len(p.pins)
    if pkg.startswith("HDR"):
        return [((i-(n-1)/2)*2.54,0,1.7,1.7,1) for i in range(n)]
    if pkg == "LGA14":
        # Conservative rectangular draft. Replace with vendor recommended corner pads before fab.
        left = [(-1.16,y,0.55,0.30,0) for y in (.75,.25,-.25,-.75)]
        bottom = [(x,-.915,.30,.55,0) for x in (-.5,0,.5)]
        return left+bottom+[(-x,-y,w,h,d) for x,y,w,h,d in left+bottom]
    if pkg in ("0603","HC49","SMA"):
        dx,w,h,d = {"0603":(.8,.85,.95,0),"HC49":(2.44,1.7,1.7,.9),"SMA":(2.15,1.6,1.8,0)}[pkg]
        return [(-dx,0,w,h,d),(dx,0,w,h,d)]
    dx,pitch,w,h,d = {"SOIC18W":(4.65,1.27,2,.6,0), "SOIC8":(2.7,1.27,1.55,.6,0),
                      "VSSOP10":(2.1,.5,1.35,.28,0), "PICO40":(8.89,2.54,1.7,1.7,1)}[pkg]
    left = [(-dx,(n/4-.5-i)*pitch,w,h,d) for i in range(n//2)]
    return left+[(-x,-y,w,h,d) for x,y,w,h,d in left]
