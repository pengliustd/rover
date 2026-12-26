"""C header for the A1 firmware, generated from the same contract as the PCB."""
from a1 import MCU,WHEELS

# net: (function, alternate function). Read from ST STM32_open_pin_data 45c0459, GPIO STM32H72_gpio_v1_0.
AF={"IMU_SCK":("SPI4_SCK",5),"IMU_MISO":("SPI4_MISO",5),"IMU_MOSI":("SPI4_MOSI",5),"I2C_SCL":("I2C1_SCL",4),"I2C_SDA":("I2C1_SDA",4),
    "M_HOST_TX":("USART2_TX",7),"M_HOST_RX":("USART2_RX",7),"M_UA_TX":("UART4_TX",8),"M_UA_RX":("UART4_RX",8),"M_UB_TX":("USART3_TX",7),"M_UB_RX":("USART3_RX",7),
    "CAN1_RX":("FDCAN1_RX",9),"CAN1_TX":("FDCAN1_TX",9),"CAN2_RX":("FDCAN2_RX",9),"CAN2_TX":("FDCAN2_TX",9),"CAN3_RX":("FDCAN3_RX",5),"CAN3_TX":("FDCAN3_TX",5),
    "M_PWM_FL":("TIM1_CH1",1),"M_PWM_RL":("TIM1_CH2",1),"M_PWM_FR":("TIM1_CH3",1),"M_PWM_RR":("TIM1_CH4",1),
    "M_ENC_FL_A":("TIM4_CH1",2),"M_ENC_FL_B":("TIM4_CH2",2),"M_ENC_RL_A":("TIM3_CH1",2),"M_ENC_RL_B":("TIM3_CH2",2),
    "M_ENC_FR_A":("TIM2_CH1",1),"M_ENC_FR_B":("TIM2_CH2",1),"M_ENC_RR_A":("TIM8_CH1",3),"M_ENC_RR_B":("TIM8_CH2",3)}
GPIO={"IMU_CS":"output, high = idle","IMU_INT":"input","INA_ALERT":"input, active low","MOTOR_EN_N":"open drain, low = request enable","PWM_OE_N":"input, high = outputs off or E-stop open",
      "LED_RUN":"output, high = on","LED_ERR":"output, high = on","ADC_5V":"analog, 5 V rail / 2","USB_DM":"USB OTG_HS, FS PHY","USB_DP":"USB OTG_HS, FS PHY","SWDIO":"SWD","SWCLK":"SWD",**{"M_DIR_"+w:"output" for w in WHEELS}}
CLOCK=80_000_000   # FDCAN kernel clock

def timing(rate,tq):
    """prescaler, seg1, seg2 for tq quanta per bit, sample point at 80 % (nominal) or 75 % (16 and 40 tq data phase)."""
    prescaler,rest=divmod(CLOCK,rate*tq)
    if rest or not prescaler: raise ValueError("no exact divider")
    seg2=round(tq*(.2 if tq==80 else .25))
    return prescaler,tq-1-seg2,seg2

def render(c):
    rows=[]
    for n,s in sorted(MCU.items()):
        pin,net=s.split()
        if net in AF: f,af=AF[net]
        elif net in GPIO: f,af=GPIO[net],-1
        else: continue
        rows.append(f'  X({net.removeprefix("M_"):<11},{pin[1]},{pin[2:]:>3},{af:>3}, "{f}", {n})')
    can=c.get("can") or {}; enc=c.get("encoder") or {}; out=["/* Generated from skills/rover-eda/scripts. Do not edit, change the contract and rebuild.",
        "   Pin map only. The A1 firmware has not been ported or run yet. */","#pragma once","",f'#define ROVER_REV "{c["revision"]}"',f'#define ROVER_MODE_{c["mode"].upper()} 1',
        f'#define ROVER_WHEEL_DIAMETER_MM {c["wheel_mm"]}',f'#define ROVER_TRACK_MM {c["track_mm"]}',f'#define ROVER_RATED_WHEEL_RPM {c["rated_wheel_rpm"]}',f'#define ROVER_ENCODER_CPR_X4 {enc.get("counts_per_rev",0)}',
        f'#define ROVER_PWM_HZ {c.get("pwm_hz",16000)}',f'#define ROVER_CAN_NODES {{{", ".join(map(str,can.get("nodes",[1,2,3,4])))}}}   /* FL FR RL RR */',"#define ROVER_HSE_HZ 25000000",f"#define ROVER_FDCAN_KERNEL_HZ {CLOCK}",""]
    for label,rate,tq in (("125K",125000,80),("250K",250000,80),("500K",500000,80),("1M",1000000,80),("DATA_2M",2000000,40),("DATA_5M",5000000,16)):
        p,a,b=timing(rate,tq); out.append(f"#define ROVER_FDCAN_{label} {{{p}, {a}, {b}, {min(b,16)}}}   /* prescaler, seg1, seg2, sjw */")
    out+=["","/* X(name, port, pin, alternate function or -1, function, LQFP100 pin) */","#define ROVER_A1_PINS(X) \\"," \\\n".join(rows),""]
    return "\n".join(out)
