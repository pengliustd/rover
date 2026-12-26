"""STM32G0B1VET6 LQFP100. Recheckable against ST's package, GPIO and CMSIS files."""
from collections import Counter
from pathlib import Path
import re
from xml.etree import ElementTree

PART="STM32G0B1VET6"
LCSC="C2829192"

# DS13560 Rev 3, fig. 3 and table 12. Use default pins (no PA11/PA12 remap).
# VDD includes VDDA. Pin 14 VSS includes VSSA. PF2 remains NRST.
PINS=dict(enumerate("""
PB9 PC10 PC11 PE4 PE5 PE6 PC12 PC13 PC14 PC15
VBAT VREF+ VDD VSS PF0 PF1 PF2 PF3 PF4 PF5
PC0 PC1 PC2 PC3 PA0 PA1 PA2 PA3 PA4 PA5
PA6 PA7 PC4 PC5 PB0 PB1 PB2 PF6 PF7 PE7
PE8 PE9 PE10 PE11 PE12 PE13 PE14 PE15 PB10 PB11
PB12 PB13 PB14 PB15 PA8 PA9 PC6 PC7 PD8 PD9
PD10 PD11 VSS VDDIO2 PD12 PD13 PD14 PD15 PA10 PA11
PA12 PF8 PA13 PA14 PA15 PC8 PC9 PD0 PD1 PD2
PD3 PD4 PD5 PD6 PD7 PF9 PF10 PF11 PF12 PF13
PB3 PB4 PB5 PE0 PE1 PE2 PE3 PB6 PB7 PB8
""".split(),1))

FIXED={11:"3V3",12:"3V3A",13:"3V3",14:"GND",15:"XIN",16:"XOUT",17:"NRST",
       63:"GND",64:"3V3"}
DIRECT={
    4:("IMU_CS","output, high = idle"),5:("IMU_INT","input, EXTI5"),
    25:("ADC_5V","ADC1_IN0, 5 V rail / 2"),
    30:("M_DIR_FL","output"),35:("M_DIR_RL","output"),
    46:("M_DIR_FR","output"),48:("M_DIR_RR","output"),
    49:("MOTOR_EN_N","open drain, low = request enable"),
    50:("PWM_OE_N","input, high = outputs off or E-stop open"),
    61:("LED_RUN","output, high = on"),62:("LED_ERR","output, high = on"),
    70:("USB_DM","USB FS DM"),71:("USB_DP","USB FS DP"),
    73:("SWDIO","SYS_SWDIO"),74:("SWCLK","SYS_SWCLK / BOOT0"),
    96:("INA_ALERT","input, active low, EXTI2"),
}

# STM32_open_pin_data 45c0459. AF0 is a valid alternate function.
MUX={
    1:("I2C_SDA","I2C1_SDA",6),100:("I2C_SCL","I2C1_SCL",6),
    2:("IMU_SCK","SPI3_SCK",4),3:("IMU_MISO","SPI3_MISO",4),7:("IMU_MOSI","SPI3_MOSI",4),
    21:("M_UA_TX","USART6_TX",4),22:("M_UA_RX","USART6_RX",4),
    33:("M_HOST_TX","USART1_TX",1),34:("M_HOST_RX","USART1_RX",1),
    59:("M_UB_TX","USART3_TX",0),60:("M_UB_RX","USART3_RX",0),
    65:("CAN1_RX","FDCAN1_RX",3),66:("CAN1_TX","FDCAN1_TX",3),
    51:("CAN2_RX","FDCAN2_RX",3),52:("CAN2_TX","FDCAN2_TX",3),
    31:("M_PWM_FL","TIM16_CH1",5),32:("M_PWM_RL","TIM17_CH1",5),
    53:("M_PWM_FR","TIM15_CH1",5),54:("M_PWM_RR","TIM15_CH2",5),
    98:("M_ENC_FL_A","TIM4_CH1",9),99:("M_ENC_FL_B","TIM4_CH2",9),
    92:("M_ENC_RL_A","TIM3_CH1",1),93:("M_ENC_RL_B","TIM3_CH2",1),
    75:("M_ENC_FR_A","TIM2_CH1",2),91:("M_ENC_FR_B","TIM2_CH2",2),
    76:("M_ENC_RR_A","TIM1_CH1",2),77:("M_ENC_RR_B","TIM1_CH2",2),
}

NETS={**FIXED,**{i:v[0] for i,v in DIRECT.items()},**{i:v[0] for i,v in MUX.items()}}
MCU={i:f"{PINS[i]} {n}" for i,n in sorted(NETS.items())}
FREE={i:pin for i,pin in PINS.items() if i not in MCU}
AF={net:(func,af) for net,func,af in MUX.values()}
GPIO=dict(DIRECT.values())

def check(mcu=MCU,af=AF):
    """Reject pin clashes and timer reuse before generating a header or a board."""
    if len(PINS)!=100 or len(NETS)!=len(FIXED)+len(MUX)+len(DIRECT):
        raise ValueError("G0B1 封装或引脚复用冲突")
    if mcu.keys()!=NETS.keys() or any(mcu[i]!=f"{PINS[i]} {n}" for i,n in NETS.items()):
        raise ValueError("G0B1 脚号、引脚名或网络与定义不符")
    if any(count!=1 for n,count in Counter(NETS.values()).items() if n not in ("3V3","GND")):
        raise ValueError("G0B1 信号网络重复")
    if len(af)!=len(MUX) or any(af.get(n)!=(func,k) for n,func,k in MUX.values()):
        raise ValueError("G0B1 AF 与选定引脚不匹配")
    timers=set()
    for wheel in ("FL","FR","RL","RR"):
        a,b=(af[f"M_ENC_{wheel}_{ch}"][0] for ch in "AB")
        timer=a.partition("_")[0]
        if a!=timer+"_CH1" or b!=timer+"_CH2" or timer in timers:
            raise ValueError(f"{wheel} 必须使用独立定时器的 CH1/CH2")
        timers.add(timer)
    pwm={f for n,(f,_) in af.items() if n.startswith("M_PWM_")}
    if timers!={"TIM1","TIM2","TIM3","TIM4"} or pwm!={"TIM15_CH1","TIM15_CH2","TIM16_CH1","TIM17_CH1"}:
        raise ValueError("编码器与 PWM 定时器分配错误")
    if len({f for f,_ in af.values()})!=len(af):
        raise ValueError("外设信号复用冲突")

def check_st(package_xml,af_xml,cmsis_header):
    """Optional independent check against local copies of the pinned ST sources."""
    check()
    package=ElementTree.parse(package_xml).getroot()
    gpio=ElementTree.parse(af_xml).getroot()
    if (package.get("RefName")!="STM32G0B1V(B-C-E)Tx" or package.get("Package")!="LQFP100"
            or gpio.get("Version")!="STM32G0Bx_gpio_v1_0"):
        raise ValueError("ST 封装或 GPIO 数据源不匹配")
    pins={int(p.get("Position")):p for p in package.findall("{*}Pin") if not p.get("Variant")}
    name=lambda p:re.split("[- ]",p.get("Name"))[0]
    if {i:name(p) for i,p in pins.items()}!=PINS:
        raise ValueError("ST 封装引脚与本地定义不符")
    mux={(name(p),s.get("Name")):s.findtext(".//{*}PossibleValue","")
         for p in gpio.findall(".//{*}GPIO_Pin") for s in p.findall("{*}PinSignal")}
    special={15:"RCC_OSC_IN",16:"RCC_OSC_OUT",25:"ADC1_IN0",70:"USB_DM",
             71:"USB_DP",73:"SYS_SWDIO",74:"SYS_SWCLK"}
    for i,pin in pins.items():
        funcs={s.get("Name") for s in pin.findall("{*}Signal")}
        if i in MUX:
            net,func,k=MUX[i]
            if func not in funcs or mux.get((name(pin),func))!=f"GPIO_AF{k}_{func.split('_')[0]}":
                raise ValueError(f"ST AF 不匹配 {i} {net} {func} AF{k}")
        elif i in DIRECT or i in special:
            if special.get(i,"GPIO") not in funcs:
                raise ValueError(f"ST 引脚功能不匹配 {i} {name(pin)}")
    if "NRST" not in pins[17].get("Name") or "BOOT0" not in pins[74].get("Name"):
        raise ValueError("复位或启动引脚不符")
    text=Path(cmsis_header).read_text(encoding="utf-8-sig").replace("\\\n"," ")
    macro=next((s for s in text.splitlines() if s.startswith("#define IS_TIM_ENCODER_INTERFACE_INSTANCE(")),"")
    if set(re.findall(r"TIM\d+",macro))!={"TIM1","TIM2","TIM3","TIM4"}:
        raise ValueError("CMSIS 编码器定时器不符")
    return dict(package_pins=len(pins),assigned=len(MCU),alternate_functions=len(AF),encoders=4)

check()

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description="用 ST 原始引脚、GPIO 与 CMSIS 文件独立核对 G0B1")
    parser.add_argument("package_xml",type=Path)
    parser.add_argument("af_xml",type=Path)
    parser.add_argument("cmsis_header",type=Path)
    args=parser.parse_args()
    print(check_st(args.package_xml,args.af_xml,args.cmsis_header))
