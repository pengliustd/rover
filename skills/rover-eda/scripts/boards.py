"""Rover core contract. STM32G0B1VET6, four copper layers. mm, top view, +Y up, angles CCW in 90 degree steps."""
import hashlib,json
import g0
from g0 import MCU, FREE
from dataclasses import dataclass
from pathlib import Path

LAYOUT=Path(__file__).resolve().parents[1]/"layouts/copper.json"

WHEELS=("FL","FR","RL","RR")
SIZE=(100,76)
HOLES=[(5,5),(95,5),(5,71),(95,71)]
# Pin numbers are the same at both ends. Signal names are always from Core's perspective.
HOST=("LINK_5V","GND","HOST_TX","GND","HOST_RX")
PORT_NAMES="5V GND CORE_TX GND CORE_RX"
JST="B5B-XH-A(LF)(SN)"
PORTS=((1,20,0,1),(2,41,4,5),(3,62,8,9),(4,83,12,13)) # J, x, Pico TX, Pico RX
HEADER=(50,5)

@dataclass
class Part:
    ref:str; value:str; package:str; xy:tuple; angle:int; pins:list
    locked:bool=False; lcsc:str=""; fit:bool=True

def dual(n,pitch,dx,w,h):
    left=[(-dx,(n/4-.5-i)*pitch,w,h,0) for i in range(n//2)]
    return left+[(-x,-y,w,h,0) for x,y,*_ in left]

def row(n,pitch,w,h,d):
    return [((i-(n-1)/2)*pitch,0,w,h,d) for i in range(n)]

def two(dx,w,h):
    return [(-dx,0,w,h,0),(dx,0,w,h,0)]

def lands(package):
    """x,y,w,h,drill at angle 0 in pad order. Checked against KiCad footprints a2aff25."""
    if package=="PICO40": return [(x,y,w,h,1) for x,y,w,h,_ in dual(40,2.54,8.89,1.7,1.7)]
    if package=="LQFP100":
        s=[(-7.675,6-.5*i,1.6,.3,0) for i in range(25)]
        return s+[(-6+.5*i,-7.675,.3,1.6,0) for i in range(25)]+[(7.675,-6+.5*i,1.6,.3,0) for i in range(25)]+[(6-.5*i,7.675,.3,1.6,0) for i in range(25)]
    if package=="LGA14":
        left=[(-1.1625,y,.625,.3,0) for y in (.75,.25,-.25,-.75)]
        low=[(x,-.9125,.3,.625,0) for x in (-.5,0,.5)]
        return left+low+[(-x,-y,w,h,d) for x,y,w,h,d in left+low]
    if package=="RN4":
        return [(x,y,w,.5 if abs(y)>1 else .4,d) for x,y,w,h,d in dual(8,.8,.9,.8,.4)]
    if package=="SOT235":
        a=dual(6,.95,1.1375,1.325,.6); return a[:4]+a[5:]
    if package=="SOT23":
        return [(-.9375,.95,1.475,.6,0),(-.9375,-.95,1.475,.6,0),(.9375,0,1.475,.6,0)]
    if package=="XTAL3225":
        return [(x,y,1.4,1.2,0) for x,y in ((-1.1,-.85),(1.1,-.85),(1.1,.85),(-1.1,.85))]
    if package=="TS1187A":
        return [(x,y,1,.75,0) for x,y in ((-3,1.875),(3,1.875),(-3,-1.875),(3,-1.875))]
    if package=="USBC16":
        sig=[(x,4.045,.6 if abs(x)>2 else .3,1.45,0) for x in (-3.25,-2.45,-1.75,-1.25,-.75,-.25,.25,.75,1.25,1.75,2.45,3.25)]
        return sig+[(x,y,1,h,.6) for x,y,h in ((-4.32,3.13,2.1),(4.32,3.13,2.1),(-4.32,-1.05,1.6),(4.32,-1.05,1.6))]
    return {"SOIC8":lambda:dual(8,1.27,2.475,1.95,.6),"VSSOP10":lambda:dual(10,.5,2.1,1.5,.3),
            "TSSOP24":lambda:dual(24,.65,2.8625,1.475,.4),"SOT236":lambda:dual(6,.95,1.1375,1.325,.6),
            "SC706":lambda:dual(6,.65,.8375,1.025,.35),"R0603":lambda:two(.825,.8,.95),"C0603":lambda:two(.775,.9,.95),
            "LED0603":lambda:two(.7875,.875,.95),"C0805":lambda:two(.95,1,1.45),"C1206":lambda:two(1.475,1.15,1.8),
            "R1206":lambda:two(1.4625,1.125,1.75),"F1206":lambda:two(1.4,1.25,1.75),"SMA":lambda:two(2,2.5,1.8),
            "IND4030":lambda:two(1.5,1.1,3.7),"XH2":lambda:row(2,2.5,1.7,2,1),"XH3":lambda:row(3,2.5,1.7,1.95,.95),
            "XH4":lambda:row(4,2.5,1.7,1.95,.95),"XH5":lambda:row(5,2.5,1.7,1.95,.95),"HDR5":lambda:row(5,2.54,1.7,1.7,1),
            "HDR2":lambda:row(2,2.54,1.7,1.7,1),"OPT0603":lambda:[(0,0,.8,.95,0)],"TP15":lambda:[(0,0,1.5,1.5,0)],"PICO40":lambda:dual(40,2.54,8.89,1.7,1.7)}[package]()

BODY={"LQFP100":(-7,-7,7,7),"XH2":(-3.7,-3.4,3.7,2.35),"XH3":(-4.95,-3.4,4.95,2.35),"XH4":(-6.2,-3.4,6.2,2.35),
      "USBC16":(-4.47,-3.65,4.47,3.65),"TS1187A":(-3.25,-2.55,3.25,2.55),"IND4030":(-2,-2,2,2),"HDR2":(-2.54,-1.27,2.54,1.27),"XH5":(-7.45,-3.4,7.45,2.35),"HDR5":(-6.35,-1.27,6.35,1.27),"PICO40":(-10.5,-25.5,10.5,25.5)}

def turn(x,y,a):
    return {0:(x,y),90:(-y,x),180:(-x,-y),270:(y,-x)}[a%360]

def pads(p):
    """Absolute pads as (number,pin name,net,x,y,w,h,drill)."""
    out=[]
    for i,((name,net),(x,y,w,h,d)) in enumerate(zip(p.pins,lands(p.package),strict=True),1):
        u,v=turn(x,y,p.angle)
        if p.angle%180: w,h=h,w
        out.append((str(i),name,net,round(p.xy[0]+u,4),round(p.xy[1]+v,4),w,h,d))
    return out

def extent(p,margin=.25):
    """Courtyard from pads and body."""
    P=pads(p); X=[v for *_,x,y,w,h,d in P for v in (x-w/2,x+w/2)]; Y=[v for *_,x,y,w,h,d in P for v in (y-h/2,y+h/2)]
    if p.package in BODY:
        a,b,c,d=BODY[p.package]
        for q in ((a,b),(c,d)):
            u,v=turn(*q,p.angle); X.append(p.xy[0]+u); Y.append(p.xy[1]+v)
    return min(X)-margin,min(Y)-margin,max(X)+margin,max(Y)+margin

# Index by physical port. Keep the other connector and component designators stable.
CAN_PORTS=((1,49),(2,37.5))

def core():
    g0.check()
    P=[]
    def add(ref,value,package,x,y,angle,names,nets,**k):
        P.append(Part(ref,value,package,(x,y),angle,[(a,"" if b=="-" else b) for a,b in zip(names.split(),nets.split(),strict=True)],**k))
    P.append(Part("U1",g0.PART,"LQFP100",(50,40),0,[tuple(MCU[i].split()) if i in MCU else (FREE[i],"") for i in range(1,101)],lcsc=g0.LCSC))
    add("J1",JST,"XH5",*HEADER,0,PORT_NAMES," ".join(HOST),locked=True,lcsc="C157991")
    # Third independent ideal-diode input. Never tie J1 to J2 or USB VBUS directly.
    add("U12","LM66100DCKR","SC706",43,12.7,0,"VIN GND CE NC ST VOUT","LINK_5V GND 5V - - 5V",lcsc="C2869734")
    add("C40","2.2uF","C0805",42.95,9.55,0,"1 2","LINK_5V GND")
    add("C41","2.2uF","C0805",46.3,13.35,0,"1 2","5V GND")
    add("D6","PESD3V3S2UT","SOT23",52.5,9.7,270,"K1 K2 A","HOST_RX HOST_TX GND",lcsc="C84276")
    # Power entry, ideal-diode OR, 3V3 buck
    add("J2","5V IN","XH2",3.4,25.5,90,"5V GND","5V_IN GND")
    add("F1","PTC 1.5A","F1206",11.2,24.25,0,"1 2","5V_IN 5V_F")
    add("D1","SMAJ5.0A","SMA",12.6,20.6,180,"K A","5V_F GND")
    add("U2","LM66100DCKR","SC706",18.2,24.3,0,"VIN GND CE NC ST VOUT","5V_F GND 5V - - 5V",lcsc="C2869734")
    add("C1","10uF","C0805",14.9,27.6,0,"1 2","5V_F GND")
    add("C2","22uF","C1206",20.6,28.2,0,"1 2","5V GND"); add("C3","22uF","C1206",20.6,20.6,0,"1 2","5V GND")
    add("U3","TLV62569DBVR","SOT235",27,25,180,"EN GND SW VIN FB","5V GND SW 5V FB")
    add("C5","10uF","C0805",24.9,28.2,180,"1 2","5V GND")
    add("L1","2.2uH","IND4030",31.6,26,0,"1 2","SW 3V3")
    add("C6","22uF","C0805",36.2,27.2,0,"1 2","3V3 GND"); add("C7","22uF","C0805",36.2,24.8,0,"1 2","3V3 GND")
    add("R1","100k 1%","R0603",28.6,21.6,180,"1 2","3V3 FB"); add("R2","22k 1%","R0603",25,21.6,180,"1 2","FB GND")
    # DS13560 fig. 15. VDD/VDDA and VDDIO2 share the same rail. No VCAP pins.
    for r,x,y,a,value,net in (
            ("C9",39.95,39.75,270,"100nF","3V3"),("C14",38.73,39.78,270,"4.7uF","3V3"),
            ("C11",60.25,40.25,270,"100nF","3V3"),("C12",61.8,40.25,270,"4.7uF","3V3"),
            ("C10",40.1,43.9,180,"100nF","3V3"),
            ("C18",39.61,42.15,180,"100nF","3V3A"),("C17",37.43,42.5,90,"1uF","3V3A")):
        add(r,value,"C0603",x,y,a,"1 2",net+" GND")
    add("FB1","0R","R0603",35.4,42.35,0,"1 2","3V3 3V3A")
    add("Y1","25MHz","XTAL3225",36.2,37.8,0,"1 G 3 G","XOUT GND XIN GND")
    add("C20","12pF","C0603",36.2,40.45,180,"1 2","XIN GND")
    add("C21","12pF","C0603",35.9,35.1,0,"1 2","XOUT GND")
    # PA14 doubles as BOOT0. JP4 normally open, mount only with the debugger removed.
    add("JP4","ROM BOOT","HDR2",68.2,52,0,"1 2","3V3 BOOT_REQ")
    add("R36","1k","R0603",65.6,55,0,"1 2","BOOT_REQ SWCLK")
    # ROM probes PB13 as SPI2 clock and PC10/PC11 as UART. Keep CAN2 recessive and IMU idle.
    add("R37","4k7","R0603",70,37.5,90,"1 2","CAN2_TX 3V3")
    add("R38","10k","R0603",34.9,48.5,0,"1 2","IMU_CS 3V3")
    add("SW1","RESET","TS1187A",5.3,47.5,90,"1 1 2 2","NRST NRST GND GND")
    add("C19","100nF","C0603",39.8,35.1,180,"1 2","NRST GND")
    add("R22","10k 1%","R0603",26.8,33,0,"1 2","5V ADC_5V"); add("R23","10k 1%","R0603",30.4,33,0,"1 2","ADC_5V GND"); add("C38","100nF","C0603",30.4,34.7,0,"1 2","ADC_5V GND")
    # Motion and input power sensing
    add("U5","LSM6DS3TR-C","LGA14",31.5,45.6,270,"SDO SDX SCX INT1 VDDIO GND GND VDD INT2 NC NC CS SCL SDA",
        "IMU_MISO GND GND IMU_INT 3V3_IMU GND GND 3V3_IMU - - - IMU_CS IMU_SCK IMU_MOSI")
    add("R35","10R","R0603",25.4,46.6,0,"1 2","3V3 3V3_IMU"); add("C22","100nF","C0603",28.4,46.6,0,"1 2","3V3_IMU GND"); add("C23","1uF","C0603",28.4,43.8,180,"1 2","3V3_IMU GND")
    add("J3","SENSE","XH3",3.4,60,90,"S+ S- GND","SENSE_P SENSE_N GND")
    add("D5","SMAJ28A","SMA",10.6,54.6,0,"K A","SENSE_P GND")
    add("R10","10R 1%","R0603",10,58,0,"1 2","SENSE_P SH_P"); add("R11","10R 1%","R0603",10,60,0,"1 2","SENSE_N SH_N")
    add("C25","100nF","C0603",12.5,59,90,"1 2","SH_P SH_N")
    add("R12","100R","R0603",10,62.4,0,"1 2","SENSE_P VBUS_F"); add("C26","100nF","C0603",12.5,63.4,90,"1 2","VBUS_F GND")
    add("U6","INA226AIDGSR","VSSOP10",16.9,60,180,"A1 A0 ALERT SDA SCL VS GND VBUS IN- IN+",
        "GND GND INA_ALERT I2C_SDA I2C_SCL 3V3 GND VBUS_F SH_N SH_P",lcsc="C49851")
    add("C24","100nF","C0603",15.6,63.6,0,"1 2","3V3 GND")
    for r,v,y,n in (("R13","4k7",62.6,"I2C_SCL"),("R14","4k7",60.9,"I2C_SDA"),("R15","10k",59.2,"INA_ALERT")):
        add(r,v,"R0603",23,y,0,"1 2",n+" 3V3")
    # Independent physical buses, each shared by multiple addressed nodes.
    for i,y in CAN_PORTS:
        u=f"U{6+i}"
        n=f"CAN{i}_"
        add(u,"TJA1051T/3","SOIC8",78.5,y,0,"TXD GND VCC RXD VIO CANL CANH S",f"{n}TX GND 5V {n}RX 3V3 {n}L {n}H GND",lcsc="C38695")
        add(f"C{26+i}","100nF","C0603",73.2,y,90,"1 2","5V GND"); add(f"C{29+i}","100nF","C0603",83.7,y-2.5,0,"1 2","3V3 GND")
        add(f"JP{i}","120R ON","HDR2",86.2,y+4.3,0,"1 2",f"{n}H TERM{i}")
        add(f"R{15+i}","120R 1W/4","R1206",87.5,y+.76,270,"1 2",f"TERM{i} {n}L")
        add(f"D{1+i}","NUP2105L","SOT23",91,y+.6,0,"K1 K2 A",f"{n}H {n}L GND")
        add(f"J{3+i}",f"CAN{i}","XH3",96.6,y,270,"CANH CANL GND",f"{n}H {n}L GND")
    # Motor command buffer: high impedance until PWM_OE_N is pulled low through the E-stop loop
    b=[("DIR","RR"),("PWM","RR"),("PWM","FR"),("DIR","FR"),("PWM","RL"),("DIR","RL"),("PWM","FL"),("DIR","FL")]
    add("U4","SN74LVC8T245PWR","TSSOP24",51.7,23.4,270,"VCCA DIR A1 A2 A3 A4 A5 A6 A7 A8 GND GND GND B8 B7 B6 B5 B4 B3 B2 B1 OE VCCB VCCB",
        "3V3 3V3 "+" ".join(f"M_{s}_{w}" for s,w in b)+" GND GND GND "+" ".join(f"B_{s}_{w}" for s,w in b[::-1])+" PWM_OE_N PWM_V PWM_V",lcsc="C27643")
    add("C34","100nF","C0603",58.3,26.3,0,"1 2","3V3 GND"); add("C35","100nF","C0603",58.3,19.9,0,"1 2","PWM_V GND")
    add("R27","0R","R0603",61.4,23.025,90,"1 2","PWM_V 3V3"); add("SB1","5V OPTION","OPT0603",61.4,20.55,90,"1","5V",fit=False)
    out=[f"{s}_{w}" for s,w in b[::-1]]
    for k,(r,x,g) in enumerate((("RN1",46.5,out[:4]),("RN2",55.5,out[4:]))):
        add(r,"4x100R","RN4",x,16.8,270,"1 2 3 4 5 6 7 8"," ".join("B_"+n for n in g[::-1])+" "+" ".join(g))
        add(f"RN{3+k}","4x10k","RN4",(36,63)[k],12.6,270,"1 2 3 4 5 6 7 8","GND GND GND GND "+" ".join(g))
    for r,w,x in (("J7","FL",25.8),("J8","FR",63),("J9","RL",37),("J10","RR",74.5)):
        add(r,"DRIVE "+w,"XH3",x,3.4,180,"PWM DIR GND",f"PWM_{w} DIR_{w} GND")
    add("J18","E-STOP NC","XH2",84.05,3.4,180,"A B","ESTOP_A ESTOP_B")
    add("R20","100R","R0603",82.6,11.2,90,"1 2","ESTOP_B MOTOR_EN_N"); add("R21","100R","R0603",85.2,11.2,90,"1 2","ESTOP_A PWM_OE_N"); add("R19","10k","R0603",61.4,25.7,0,"1 2","PWM_OE_N 3V3")
    # Encoders
    e=["ENC_FL_B","ENC_FL_A","ENC_RL_B","ENC_RL_A","ENC_FR_B","ENC_FR_A","ENC_RR_B","ENC_RR_A"]
    for k,(x,g) in enumerate(((41.5,e[:4]),(56.5,e[4:]))):
        add(f"RN{5+k}","4x1k","RN4",x,60,270,"1 2 3 4 5 6 7 8"," ".join(g[::-1])+" "+" ".join("M_"+n for n in g))
        add(f"RN{7+k}","4x4k7","RN4",x,64.6,270,"1 2 3 4 5 6 7 8","3V3 3V3 3V3 3V3 "+" ".join(g))
    for r,w,x in (("J11","FL",19.05),("J12","FR",47.85),("J13","RL",33.45),("J14","RR",62.25)):
        add(r,"ENC "+w,"XH4",x,71.6,180,"V A B GND",f"ENC_V ENC_{w}_A ENC_{w}_B GND")
    add("F2","PTC 0.5A","F1206",70.8,65.6,180,"1 2","ENC_S ENC_V"); add("C36","10uF","C0805",67,65.6,180,"1 2","ENC_V GND")
    add("R29","0R","R0603",74.6,66.425,90,"1 2","ENC_S 3V3"); add("SB2","5V OPTION","OPT0603",74.6,63.95,90,"1","5V",fit=False)
    # Serial ports, host link, USB, debug, indicators
    add("J15","UART A","XH3",15,3.4,180,"TX RX GND","UA_TX UA_RX GND"); add("R31","100R","R0603",17.5,11.2,270,"1 2","M_UA_TX UA_TX"); add("R32","100R","R0603",15,11.2,270,"1 2","M_UA_RX UA_RX")
    add("J16","UART B","XH3",82.6,71.6,180,"TX RX GND","UB_TX UB_RX GND"); add("R33","100R","R0603",85.1,66.9,90,"1 2","M_UB_TX UB_TX"); add("R34","100R","R0603",82.6,66.9,90,"1 2","M_UB_RX UB_RX")
    add("R8","100R","R0603",49.5,12.4,270,"1 2","M_HOST_TX HOST_TX"); add("R9","100R","R0603",55.5,12.4,270,"1 2","M_HOST_RX HOST_RX")
    add("J17","SWD","HDR5",69.5,58.5,0,"3V3 SWDIO SWCLK NRST GND","3V3 SWDIO SWCLK NRST GND")
    add("J19","USB-C","USBC16",96.4,61,90,"A1B12 A4B9 B8 A5 B7 A6 A7 B6 A8 B5 A9B4 A12B1 SH1 SH2 SH3 SH4",
        "GND VBUS - CC1 USB_CM USB_CP USB_CM USB_CP - CC2 VBUS GND GND GND GND GND")
    add("R6","5k1","R0603",88.7,57.4,0,"1 2","GND CC1"); add("R7","5k1","R0603",88.7,63.9,0,"1 2","GND CC2")
    add("U11","USBLC6-2SC6","SOT236",87,61.2,180,"IO1 GND IO2 IO2 VBUS IO1","USB_CM GND USB_CP USB_DP VBUS USB_DM")
    add("U10","LM66100DCKR","SC706",80,60.6,270,"VIN GND CE NC ST VOUT","VBUS GND 5V - - 5V",lcsc="C2869734"); add("C37","1uF","C0603",80.9,57.9,0,"1 2","5V GND"); add("C39","1uF","C0603",80.6,63.4,180,"1 2","VBUS GND")
    for r,v,y,n in ((1,"PWR",17.6,"3V3"),(2,"RUN",14.8,"LED_RUN"),(3,"ERR",12,"LED_ERR")):
        add(f"R{23+r}","1k","R0603",90,y,0,"1 2",f"{n} LED{r}"); add(f"LED{r}",v,"LED0603",93.6,y,180,"K A",f"GND LED{r}")
    for i,(n,x,y) in enumerate((("5V",15,15.5),("3V3",40,26),("GND",40,22.4),("GND",24,54),("PWM_OE_N",66,22)),1): add(f"TP{i}",n,"TP15",x,y,0,"1",n,fit=False)
    return SIZE,HOLES,P

# Inner layer copper. L2 is solid GND. L3 carries two disjoint supply areas.
ZONES=[(15,"GND",[(.5,.5),(99.5,.5),(99.5,75.5),(.5,75.5)]),
       (16,"3V3",[(.5,75.5),(99.5,75.5),(99.5,67.8),(70.1,67.8),(70.1,23.2),(29.9,23.2),(29.9,31.5),(13,31.5),(13,.5),(.5,.5)]),
       (16,"5V",[(13.5,31),(29.4,31),(29.4,22.7),(70.6,22.7),(70.6,67.3),(99.5,67.3),(99.5,.5),(13.5,.5)])]
POURS=[(1,"GND"),(2,"GND")]
NPTH=[(93.8,58.11,.65),(93.8,63.89,.65)]

def hand():
    """Copper fixed by intent before any search: supply path, buck loop, Kelvin sense, CAN bus side, USB pair."""
    t=[("LINK_5V",1,.85,[(45,5),(45,6.0),(42,9),(40.6,10.4),(40.6,12.9),(41.05,13.35)]),("LINK_5V",1,.4,[(41.05,13.35),(42.1625,13.35)]),
       ("5V",1,.45,[(43.8375,13.35),(45.35,13.35)]),("5V",1,.65,[(45.35,13.35),(45.35,14.45)]),
       ("5V_IN",1,2,[(3.4,24.25),(9.8,24.25)]),("5V_F",1,1.5,[(12.6,24.25),(15.4,24.25)]),("5V_F",1,.5,[(15.4,24.25),(16.1,24.95),(17.3625,24.95)]),
       ("5V_F",1,1.2,[(14.6,20.6),(14.6,24.25)]),("5V_F",1,1,[(13.95,27.6),(13.95,24.25)]),
       ("5V",1,.5,[(19.0375,24.95),(19.125,25.6)]),("5V",1,1.1,[(19.125,25.75),(19.125,28.2)]),("5V",1,1.4,[(19.125,28.2),(17.4,28.2)]),
       ("5V",1,.4,[(17.3625,23.65),(17.3625,22.4),(19.125,20.64)]),("5V",1,1.2,[(19.125,20.6),(17.8,20.6)]),
       ("5V",1,1,[(25.85,29.6),(25.85,26.2)]),("5V",1,.4,[(28.1375,24.05),(28.1375,23)]),
       ("SW",1,.8,[(28.1375,25.95),(30.1,25.95)]),("GND",1,.4,[(28.1375,25),(27,25)]),("GND",1,1,[(23.95,28.2),(23.95,29.6)]),
       ("3V3",1,1.6,[(33.1,26),(35.25,26)]),("3V3",1,1,[(35.25,24.8),(35.25,27.2)]),("3V3",1,1.4,[(34.2,26),(34.2,29.2)]),
       ("GND",1,1.2,[(10.6,20.6),(10.6,18.8)]),
       ("SENSE_P",1,.3,[(3.4,57.5),(8.3,57.5),(8.8,58),(9.175,58)]),("SENSE_N",1,.3,[(3.4,60),(9.175,60)]),
       ("SH_P",1,.25,[(10.825,58),(12.27,58),(12.5,58.225),(13.4,58.225),(14.175,59),(14.8,59)]),
       ("SH_N",1,.25,[(10.825,60),(12.27,60),(12.5,59.775),(13.4,59.775),(13.675,59.5),(14.8,59.5)]),
       ("SENSE_P",1,1,[(3.4,57.5),(5.6,55.3),(8,55)]),
       # Route VREF+ through the 100 nF and 1 uF pair without changing layers.
       ("3V3",1,.2,[(42.325,41),(41.48,41),(41.2,41.28),(41.2,42.85),(40.875,43.175),(40.875,43.9)]),
       ("3V3A",1,.2,[(42.325,40.5),(41.33,40.5),(40.8,41.03),(40.8,41.735),(40.385,42.15)]),
       ("3V3A",1,.25,[(40.385,42.15),(40.385,41.325),(37.83,41.325),(37.43,41.725),(36.85,41.725),(36.225,42.35)]),
       ("XIN",1,.2,[(42.325,39),(41.35,39),(40.55,38.2),(38.1,38.2),(37.65,38.65),(37.3,38.65)]),
       ("XIN",1,.2,[(37.3,38.65),(37.3,40.125),(36.975,40.45)]),
       ("XOUT",1,.2,[(42.325,38.5),(41.45,38.5),(38.95,36),(35.9,36),(35.1,36.8)]),
       ("XOUT",1,.2,[(35.1,36.95),(35.1,35.1)]),
       ("VBUS",1,.5,[(92.355,63.45),(91.55,63.45),(90.1,64.9),(82.9,64.9),(81.4,63.4)]),("VBUS",1,.4,[(81.375,63.4),(80.65,62.675),(80.65,61.5)]),
       ("ENC_S",1,.8,[(72.2,65.6),(74.6,65.6)]),("ENC_V",1,1,[(69.4,65.6),(67.95,65.6)]),("ENC_V",1,.8,[(67.95,65.6),(67.95,67.9)]),("ENC_V",1,.8,[(67.5,67.9),(68.4,67.9)]),("ENC_V",2,.8,[(68.4,67.9),(22.8,67.9)])]
    v=[("5V",45.35,14.45),("5V",17.8,27.75),("5V",17.8,28.65),("5V",17,28.2),("5V",17.8,20.2),("5V",17.8,21),("5V",25.4,29.7),("5V",26.3,29.7),("5V",28.1375,22.95),
       ("GND",27,25),("GND",23.5,29.6),("GND",24.4,29.6),("GND",10.2,18.8),("GND",11,18.8),
       ("3V3",33.8,28.5),("3V3",34.6,28.5),("3V3",33.8,29.3),("3V3",34.6,29.3),("ENC_V",67.5,67.9),("ENC_V",68.4,67.9)]
    t+=[("ENC_V",2,.8,[(x,67.9),(x,71.6)]) for x in (22.8,37.2,51.6,66)]
    for i,y in CAN_PORTS:
        h,l=f"CAN{i}_H",f"CAN{i}_L"
        t+=[(h,1,.25,[(80.975,y+.635),(89.15,y+.635),(90.0625,y+1.5475),(93.6475,y+1.5475),(94.6,y+2.5),(96.6,y+2.5)]),(h,1,.25,[(84.93,y+4.3),(84.93,y+.635)]),
            (l,1,.25,[(80.975,y-.635),(86.9,y-.635),(86.9675,y-.7025),(87.5,y-.7025),(89.0825,y-.7025),(89.435,y-.35),(90.0625,y-.35),(94.25,y-.35),(94.6,y),(96.6,y)]),(f"TERM{i}",1,.3,[(87.47,y+4.3),(87.47,y+2.2225)]),
            ("GND",1,.4,[(91.9375,y+.6),(93.2,y+.6)]),("5V",1,.4,[(76.025,y-.635),(73.2,y-.635)]),("GND",1,.4,[(76.025,y+.635),(73.2,y+.635)])]
        v+=[("GND",93.2,y+.6)]
    dm=[(57.675,43.5),(64.6328,43.5),(76.5328,55.4),(81.9828,55.4),(83.8,57.2172),(83.8,60.0),(84.05,60.25),(85.8625,60.25)]
    dp=[(57.675,44),(64.5672,44),(76.3672,55.8),(81.8172,55.8),(83.4,57.3828),(83.4,60.8),(84.75,62.15),(85.8625,62.15)]
    t+=[("USB_DM",1,.2,dm),("USB_DP",1,.2,dp),
        ("USB_CP",1,.2,[(92.355,60.75),(93.5,60.75),(93.5,61.75),(92.355,61.75)]),("USB_CP",1,.2,[(92.355,61.75),(89.4,61.75),(89,62.15),(88.1375,62.15)]),
        ("USB_CM",1,.2,[(92.355,60.25),(91.2,60.25),(91.2,61.25),(92.355,61.25)]),("USB_CM",1,.2,[(91.2,61.25),(90.4,61.25),(89.4,60.25),(88.1375,60.25)])]
    return t,v

# Same-layer links that must exist even though both ends also reach a plane.
LINKS=[("U1.13","C9.1"),("U1.14","C9.2"),
       ("U1.63","C11.2"),("U1.64","C11.1"),("U4.1","C34.1"),("U6.6","C24.1")]
# Links that also share one plane via: supply from another zone, or neighbours with no room for two holes.
JOINS=[("U5.6","U5.7"),("U7.5","C30.1"),("U8.5","C31.1")]
# Keep foreign nets off L1 around the switching node. (layer,x0,y0,x1,y1,allowed nets)
# The second entry keeps tracks and vias out from under the IMU body.
KEEPOUT=[(1,24.8,22.9,33.9,28.6,{"5V","GND","SW","3V3","FB"}),(1,30.95,44.85,32.05,46.35,set()),(2,30.7,44.6,32.3,46.6,set())]
POWER={"GND","3V3","5V","3V3A","VBUS","ENC_S","ENC_V","PWM_V","3V3_IMU","5V_F","LINK_5V"}
# Do not let L4 signals cross the L3 supply split. Use L1 over solid L2 there.
SPLIT_GAPS=[(13,.5,13.5,31.5),(13,31,29.9,31.5),(29.4,22.7,29.9,31.5),
            (29.4,22.7,70.6,23.2),(70.1,22.7,70.6,67.8),(70.1,67.3,99.5,67.8)]
KEEPOUT.extend((2,round(x-.3,3),round(y-.3,3),round(u+.3,3),round(v+.3,3),POWER)
               for x,y,u,v in SPLIT_GAPS)

DOCK_SIZE=(132,76)
ANTENNA=(103,31.5)   # no copper right of x and below y
DOCK_OUTLINE=[(.5,.5),(ANTENNA[0],.5),ANTENNA,(131.5,ANTENNA[1]),(131.5,75.5),(.5,75.5)]
DOCK_ZONES=[(15,"GND",DOCK_OUTLINE),(16,"3V3",DOCK_OUTLINE)]
DOCK_POURS=[(1,"GND"),(2,"GND")]
DOCK_KEEPOUT=[(1,ANTENNA[0]+2.6,.2,131.8,28.2,set()),(2,ANTENNA[0]+2.6,.2,131.8,28.2,set()),*( (z,108.05,.2,123.95,31.95,set()) for z in (1,2) )]

def harness(i):
    """Neutral link pin names on a straight 1:1 JST cable. Each UART has its own nets."""
    tag="" if i==1 else f"_{i}"
    return (f"PORT{i}_5V","GND","HOST_TX"+tag,"GND","HOST_RX"+tag)

def dock():
    """Four separately buffered UARTs. Power the harness from a protected external 5 V rail only."""
    P=[]
    def add(ref,value,package,x,y,angle,names,nets,**k):
        P.append(Part(ref,value,package,(x,y),angle,[(a,"" if b=="-" else b) for a,b in zip(names.split(),nets.split(),strict=True)],**k))
    gp={2:"LED_LINK"}
    for i,x,tx,rx in PORTS:
        tag="" if i==1 else f"_{i}"
        gp[tx]="P_TX"+tag
        gp[rx]="P_RX"+tag
    layout=[0,1,"GND",2,3,4,5,"GND",6,7,8,9,"GND",10,11,12,13,"GND",14,15,16,17,"GND",18,19,20,21,"GND",22,"RUN",26,27,"AGND",28,"ADC_VREF","3V3","3V3_EN","GND","VSYS","VBUS"]
    P.append(Part("U1","Raspberry Pi Pico W","PICO40",(116,48),0,[(f"GP{n}",gp.get(n,"")) if isinstance(n,int) else (n,{"GND":"GND","AGND":"GND","RUN":"RUN","3V3":"3V3","VSYS":"VSYS"}.get(n,"")) for n in layout],locked=True))
    add("J5","B2B-XH-A(LF)(SN)","XH2",4,29.25,90,"5V GND","VIN5 GND",lcsc="C158012")
    add("F5","PTC 2A","F1206",10.5,28,0,"1 2","VIN5 BUS5")
    add("D5","SMAJ5.0A","SMA",19,35,0,"K A","BUS5 GND")
    add("D6","SS34","SMA",97,34.2,180,"K A","VSYS BUS5")
    add("C3","22uF","C1206",13.5,35,90,"1 2","BUS5 GND")
    add("C4","10uF","C0805",128.4,69.59,90,"1 2","VSYS GND")
    for i,x,tx,rx in PORTS:
        link=harness(i)
        rail,_,ctx,_,crx=link
        n=10*i
        v=f"V{i}_3V3"
        ip,op=f"IN{i}",f"OUT{i}"
        add(f"J{i}",JST,"XH5",x,5,0,PORT_NAMES," ".join(link),locked=True,lcsc="C157991")
        add(f"F{i}","PTC 0.75A","F1206",x-5,25.5,270,"1 2",f"BUS5 {rail}")
        add(f"D{i}","PESD3V3S2UT","SOT23",x+2.5,9.7,270,"K1 K2 A",f"{crx} {ctx} GND",lcsc="C84276")
        # Port-powered Ioff buffers. Neither UART signal is commoned between ports.
        add(f"U{2*i}","TLV75533PDBVR","SOT235",x-1,20,0,"IN GND EN NC OUT",f"{rail} GND {rail} - {v}",lcsc="C404027")
        add(f"C{n+1}","2.2uF","C0805",x-1.9,23.9,0,"1 2",f"{rail} GND")
        add(f"C{n+2}","2.2uF","C0805",x+3.2,21.2,0,"1 2",f"{v} GND")
        add(f"U{2*i+1}","SN74LVC2G17DBVR","SOT236",x+2.5,16,90,"1A GND 2A 2Y VCC 1Y",f"{ip} GND {gp[tx]} {op} {v} {gp[rx]}",lcsc="C10429")
        add(f"C{n+3}","100nF","C0603",x+2.5,18.8,0,"1 2",f"{v} GND")
        add(f"R{n+1}","100R","R0603",x-.5,12.2,90,"1 2",f"{ctx} {ip}")
        add(f"R{n+2}","100R","R0603",x+5.5,12.2,90,"1 2",f"{crx} {op}")
        add(f"R{n+3}","47k","R0603",x-1.6,15.8,90,"1 2",f"{ip} {v}")
        add(f"R{n+4}","47k","R0603",x+6,16,90,"1 2",f"{gp[tx]} {v}")
    add("R3","1k","R0603",102.6,61.5,90,"1 2","3V3 LED1"); add("LED1","PWR","LED0603",102.6,57.6,90,"K A","GND LED1")
    add("R4","1k","R0603",104.6,61.5,90,"1 2","LED_LINK LED2"); add("LED2","LINK","LED0603",104.6,57.6,90,"K A","GND LED2")
    add("SW1","RUN RESET","TS1187A",102.2,46,90,"1 1 2 2","RUN RUN GND GND")
    add("C1","10uF","C0805",128.4,59.6,90,"1 2","3V3 GND"); add("C2","100nF","C0603",128.4,63.4,90,"1 2","3V3 GND")
    for i,(n,x,y) in enumerate((("HOST_TX",18,9),("HOST_RX",27,9),("GND",9,40),("3V3",128.4,55.6),("BUS5",13.5,40)),1): add(f"TP{i}",n,"TP15",x,y,0,"1",n,fit=False)
    return DOCK_SIZE,HOLES,P
DOCK_BULK=dict(C1=2,C2=1,C3=2,C4=1,TP3=2)
DOCK_POWER={"GND","3V3","VSYS","BUS5","VIN5"}|{harness(i)[0] for i,*_ in PORTS}|{f"V{i}_3V3" for i,*_ in PORTS}
BULK=dict(C1=2,C2=3,C3=3,C5=2,C6=3,C7=3,C14=1,C12=1,D1=3,D5=3,C36=2,U2=1,L1=2,C17=1,C39=1,C37=1)

def dock_hand():
    """The external supply feeds a wide trunk, four fused branches and a diode into VSYS."""
    t=[("VIN5",1,1.8,[(4,28),(9.1,28)]),("BUS5",1,1.65,[(11.9,28),(11.9,28.9),(13.5,30.5),(91.3,30.5),(95,34.2)]),
       ("BUS5",1,1,[(13.5,30.5),(13.5,33.525)]),("BUS5",1,1,[(17,30.5),(17,35)]),
       ("VSYS",1,.85,[(99,34.2),(100.1,35.30),(105.5,35.30)]),
       ("VSYS",1,.4,[(105.5,35.30),(109,35.30)]),
       ("VSYS",1,.9,[(109,35.30),(114,40.30),(114,64.59),(119,69.59),(124.89,69.59),(126.44,69.59),(127.39,68.64),(128.4,68.64)])]
    for i,x,_,_ in PORTS:
        v=harness(i)[0]
        t+=[("BUS5",1,1,[(x-5,30.5),(x-5,26.9)]),
            (v,1,.95,[(x-5,24.1),(x-5,5)]),
            (v,1,.55,[(x-5,23.9),(x-2.85,23.9)]),
            (v,1,.55,[(x-5,20.95),(x-2.1375,20.95)])]
    return t,[]

# Copper-free areas written into the project: (layers,x,y,w,h with x,y at the top left corner,name)
REGIONS={"Core":[((1,),30.95,46.35,1.1,1.5,"IMU")],"Dock":[((1,2,15,16),108.5,31.5,15,31.3,"ANTENNA")]}
BLOCKS={"Core":[("1  POWER IN / USB OR-ING","J2 F1 D1 U2 C1 C2 C3 TP1 U10 C37 C39 U12 C40 C41"),("2  3V3 BUCK / 5V MONITOR","U3 C5 L1 C6 C7 R1 R2 R22 R23 C38 TP2 TP3"),("3  MCU  "+g0.PART,"U1"),
    ("4  MCU SUPPLY, CLOCK, RESET","Y1 SW1 C20 C21 C19 C9 C10 C11 C12 C14 FB1 C17 C18 JP4 R36"),
    ("5  CAN FD x2","U7 U8 D2 D3 J4 J5 JP1 JP2 R16 R17 C27 C28 C30 C31 R37"),
    ("6  MOTOR COMMAND BUFFER / E-STOP LOOP","U4 RN1 RN2 RN3 RN4 J7 J8 J9 J10 J18 R20 R21 R19 C34 C35 R27 SB1 TP5"),
    ("7  WHEEL ENCODERS","RN5 RN6 RN7 RN8 J11 J12 J13 J14 F2 C36 R29 SB2"),
    ("8  IMU / INPUT V-I SENSE","U5 U6 J3 D5 R35 C22 C23 R10 R11 R12 C24 C25 C26 R13 R14 R15 TP4 R38"),
    ("9  HOST, UART, USB, SWD, LED","U11 J1 D6 J15 J16 J17 J19 R8 R9 R31 R32 R33 R34 R6 R7 R24 R25 R26 LED1 LED2 LED3")],
  "Dock":[("1  PICO W / Wi-Fi","U1 SW1 C1 C2 R3 LED1 R4 LED2 TP4"),
          ("2  EXT 5V / USB OR-ING","J5 F5 D5 D6 C3 C4 TP3 TP5")]+[
          (f"{i+2}  CORE {i} / "+("UART"+str(i-1) if i<=2 else "PIO + DMA"),
           f"J{i} F{i} D{i} U{2*i} U{2*i+1} C{i}1 C{i}2 C{i}3 R{i}1 R{i}2 R{i}3 R{i}4"+(" TP1 TP2" if i==1 else ""))
          for i,*_ in PORTS]}
def labels(name):
    """Board text as (text,x,y,height mil,origin)."""
    if name=="Dock":
        t=[("ROVER DOCK  /  Wi-Fi",37,64,80,"C"),("JST XH  /  5V - G - CORE TX - G - CORE RX",44,56,48,"C"),
           ("1:1 CABLE   /   3V3 UART   /   115200 8N1",44,51,42,"C"),
           ("J5  5V ONLY   /   2A MAX",29,43,40,"C"),("5V",7.2,25.1,36,"C"),("G",7.2,32.7,36,"C"),
           ("KEEP ANTENNA END CLEAR",118,12,40,"C"),("PWR",102.6,55.2,30,"C"),
           ("LINK",104.9,54.2,30,"C"),("RUN",102.2,41.2,32,"C"),("USB THIS END",116,75,34,"C")]
        for i,x,tx,rx in PORTS:
            t.extend([(f"J{i}  5V G TX G RX",x,1.02,29,"C"),(f"J{i}  /  TCP {8765+i}",x,29.1,40,"C"),
                      ("UART"+str(i-1) if i<=2 else "PIO",x+2,26.2,32,"C")])
        return t
    t=[("ROVER CORE",25.5,18.6,60,"C"),(g0.PART+"  2x CAN FD",25.5,16.8,32,"C"),("5V ONLY",4.2,30.4,36,"C"),("5V",7.1,24.25,32,"L"),("G",7.1,26.75,32,"L"),
       ("SENSE",4.2,66,36,"C"),("S+",7.05,57.5,30,"L"),("S-",7.05,60,30,"L"),("G",7.05,62.5,30,"L"),("RESET",5.3,52,32,"C"),
       ("FRONT  ^",31,55.5,60,"C"),("J1  5V G TX G RX",50,1.02,29,"C"),("BOOT0",68.2,49.8,28,"C"),("USB",89.5,67.2,32,"C"),("LOOP",84.05,7.7,32,"C"),("E-STOP",84.05,9,36,"C")]
    for w,x in (("FL",25.8),("RL",37),("FR",63),("RR",74.5)):
        t+=[("GND",x-2.5,7.7,30,"C"),("DIR",x,7.7,30,"C"),("PWM",x+2.5,7.7,30,"C"),("DRIVE "+w,x,9,36,"C")]
    for w,x in (("FL",19.05),("RL",33.45),("FR",47.85),("RR",62.25)):
        t+=[("GND",x-3.75,68.3,30,"C"),("B",x-1.25,68.3,30,"C"),("A",x+1.25,68.3,30,"C"),("V",x+3.75,68.3,30,"C"),("ENC "+w,x-2.5,67,36,"C")]
    for n,x,y in (("UART A",15,9),("UART B",82.6,67.2)):
        q=7.7 if y<20 else 68.4; t+=[("GND",x-2.5,q,30,"C"),("RX",x,q,30,"C"),("TX",x+2.5,q,30,"C")]+([(n,x,y,36,"C")] if y<20 else [(n,89.7,74.3,32,"C")])
    for i,y in CAN_PORTS: t+=[(f"CAN{i}  H L G",95.2,y+5.75,34,"C"),("120R",86.2,y+6,30,"C")]
    for n,y in (("PWR",17.6),("RUN",14.8),("ERR",12)): t.append((n,95.2,y,30,"L"))
    for i,n in enumerate(("3V3","DIO","CLK","RST","G")): t.append((n,64.42+2.54*i,60.5,30,"C"))
    return t+[("PWM 3V3",62.4,24.3,28,"L"),("OR 5V",62.4,20.6,28,"L"),("ENC 3V3",75.5,67.2,28,"L"),("OR 5V",75.5,63.9,28,"L")]
def boards():
    return {"Core":dict(board=core(),zones=ZONES,pours=POURS,npth=NPTH,layers=4,hand=hand(),links=LINKS,joins=JOINS,keepout=KEEPOUT,
                        planes={"GND","3V3","5V"},power=POWER,bulk=BULK,pitch=5.5),
            "Dock":dict(board=dock(),zones=DOCK_ZONES,pours=DOCK_POURS,npth=[],layers=4,outline=DOCK_OUTLINE,hand=dock_hand(),links=[],joins=[],
                        keepout=DOCK_KEEPOUT,planes={"GND","3V3"},power=DOCK_POWER,bulk=DOCK_BULK,pitch=10)}

def fingerprint(name):
    """Changes whenever anything that invalidates the saved copper changes."""
    d=boards()[name]; size,holes,parts=d["board"]
    seen=[size,holes,[(p.ref,p.package,p.xy,p.angle,p.pins,[tuple(q) for q in lands(p.package)]) for p in parts],d["zones"],d["pours"],d["npth"],d["hand"],d["links"],d["joins"],
          [(*k[:5],sorted(k[5])) for k in d["keepout"]],d["pitch"],sorted(d["bulk"].items()),d["layers"],"annulus-1"]
    return hashlib.sha256(repr(seen).encode()).hexdigest()[:16]
def saved(name):
    data=json.loads(LAYOUT.read_text(encoding="utf-8"))[name]
    if data["contract"]!=fingerprint(name): raise ValueError(name+" 的器件、网络或布局已改，保存的布线不再适用。先运行 rover.py route。")
    return data
