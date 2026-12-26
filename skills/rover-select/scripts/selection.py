"""Preliminary wheel, drive, and input-sensing checks. No catalog or web dependency."""
from math import pi, radians, sin, cos, isfinite

FIELDS = {
    "motors":"已有电机的型号、数量与有刷/无刷类型是什么？",
    "mass_kg":"含电池和载荷的总质量是多少 kg？",
    "payload_kg":"其中有效载荷有多少 kg？",
    "wheel_mm":"轮胎带载直径是多少 mm？",
    "track_mm":"左右轮中心距是多少 mm？",
    "speed_mps":"直行目标速度是多少 m/s？",
    "grade_deg":"最大坡度是多少度？",
    "accel_mps2":"期望直线加速度是多少 m/s²？",
    "rolling":"地面滚阻系数取多少，依据是什么？",
    "efficiency":"传动效率按多少估算？",
    "rated_wheel_rpm":"减速后带载额定转速是多少 rpm？",
    "rated_wheel_nm":"减速后连续可用转矩是多少 N·m？",
    "battery_min_v":"欠压截止电压是多少 V？",
    "battery_max_v":"满充电压是多少 V？",
    "transient_v":"含回生尖峰，驱动和采样端最大电压是多少 V？",
    "motor_a":"单轮持续电流是多少 A？",
    "stall_a":"单轮堵转峰值是多少 A，维持多久？",
    "electronics_peak_a":"其他负载在电池侧的合计峰值是多少 A？",
    "driver":"复用或候选驱动的具体型号、数量是什么？",
    "driver_max_v":"驱动允许的最高工作电压是多少 V？",
    "driver_cont_a":"驱动在当前散热条件下每路持续额定电流是多少 A？",
    "driver_peak_a":"在所需峰值持续时间内，每路可用峰值是多少 A？",
    "mode":"本次使用 CAN、UART 还是 PWM+方向？",
    "feedback":"需要轮速、故障、电流、车体运动或总功耗中的哪些？",
    "budget_cny":"新增采购预算是多少元？",
    "reused":"已有部件中哪些确认可复用？",
    "shunt_mohm":"外置四端分流器阻值是多少 mΩ？",
    "shunt_w":"分流器可连续耗散多少 W？"
}

def positive(x, zero=False):
    return type(x) in (int,float) and isfinite(x) and (x>=0 if zero else x>0)

def assess(c):
    questions, issues, notes = [], [], []
    results = {}
    if c.get("platform","g0b1")!="g0b1":
        issues.append("当前工程仅支持 platform=g0b1，其他主控需重做接口和电路评审。")
    can = c.get("can", {})
    if not isinstance(can,dict):
        issues.append("can 应为包含 bus、nodes、bitrate 和 protocol 的配置对象。")
        can = {}
    bus = can.get("bus", 1)
    if type(bus) is not int or bus not in (1,2):
        issues.append("STM32G0B1 仅有两路原生 FDCAN，请将 can.bus 设为 1 或 2。")
    levels=(3.3,5)
    volts="3.3 V 或 5 V"
    mode=c.get("mode")
    first=("motors","battery_max_v","stall_a","mode","feedback","mass_kg","speed_mps","wheel_mm","driver")
    for k in (*first,*(key for key in FIELDS if key not in first)):
        q=FIELDS[k]
        if k=="motors" and c.get("motor_count")==4:
            q="已有四台电机的型号是什么？有刷还是无刷？"
        if k in ("motors","driver","mode"):
            valid=isinstance(c.get(k),str) and bool(c[k].strip())
        elif k in ("feedback","reused"):
            valid=isinstance(c.get(k),list) and (bool(c[k]) or k=="reused")
        else:
            valid=positive(c.get(k),k in ("grade_deg","accel_mps2","payload_kg","electronics_peak_a","rolling","budget_cny"))
        if not valid:
            questions.append(f"[{k}] {q}")
    if mode in ("pwm","can","uart") and "MD10C" in str(c.get("driver","")).upper() and mode!="pwm":
        issues.append("MD10C 为 PWM 驱动，不能直接接 CAN 或 UART。请核实驱动型号和协议。")
    if c.get("motor_count",4)!=4:
        issues.append("四轮独立驱动需要四台匹配电机，请先核对数量。")
    if mode=="pwm":
        if c.get("logic_v") not in levels or not positive(c.get("pwm_hz")):
            questions.append(f"确认驱动接受 {volts} 高电平、PWM 频率及独立方向输入。")
        if c.get("logic_v")==5:
            notes.append("驱动要求 5 V 时，先核对缓冲器和驱动规格，再将 R27 改接 5 V 侧，禁止两侧同时接通。")
        enc=c.get("encoder") or {}
        if not isinstance(enc,dict):
            enc={}
        if "wheel_rpm" in (c.get("feedback") or []) or c.get("encoder"):
            if enc.get("type")=="AB" and enc.get("level_v") in levels and positive(enc.get("counts_per_rev")):
                notes.append(f"P01 · {enc['level_v']} V AB 编码器候选，先核对四倍频后的每轮计数和最高边沿率。")
                if positive(c.get("rated_wheel_rpm")):
                    hz=c["rated_wheel_rpm"]*enc["counts_per_rev"]/60
                    results.update(encoder_rated_edges_hz_per_wheel=hz,encoder_rated_edges_hz_all=4*hz)
                    notes.append("边沿率按额定轮速及轮端四倍频计数估算。另用最高空载转速核对定时器滤波和计数器回绕。")
                if enc["level_v"]==5:
                    notes.append("5 V 编码器须核对输出类型、主控各输入脚的 5 V 耐受和 R29 供电选择。未核实前禁止接入 5 V 信号。")
            else:
                issues.append(f"P02 · 需要每轮补装或适配 {volts} AB 编码器。PWM 占空比不能证明实际轮速。")
        for f in ("fault","current"):
            if f in (c.get("feedback") or []):
                issues.append("PWM 排针无驱动器 "+f+" 回传，需附加采集或改用有反馈协议。")
    elif mode in ("can","uart"):
        spec=can if mode=="can" else c.get("uart")
        if not isinstance(spec,dict):
            spec={}
        ids=spec.get("nodes" if mode=="can" else "channels",[])
        if not isinstance(ids,list) or len(ids)!=4 or not all(type(i)==int and 1<=i<=127 for i in ids) or len(set(ids))!=4:
            issues.append("FL/FR/RL/RR 必须各有唯一节点或通道，样例范围 1~127。")
        if not spec.get("protocol"):
            questions.append("提供驱动协议版本、单位、字节序、超时策略和应答字段。")
        if mode=="uart" and (spec.get("level_v")!=3.3 or spec.get("format")!="8N1" or not positive(spec.get("baud"))):
            issues.append("当前接口仅适合 3.3 V TTL、8N1、有明确波特率的多通道驱动。")
        if mode=="can" and (spec.get("bitrate") not in (125000,250000,500000,1000000)
                            or spec.get("data_bitrate") not in (None,2000000,5000000)):
            issues.append("当前 FDCAN 位时序覆盖仲裁段 125k、250k、500k、1M 与数据段 2M、5M，其他速率需重新计算并验证。")
        if mode=="can" and type(bus) is int and bus in (1,2):
            notes.append(f"四轮共用 CAN{bus}（J{bus+3}），节点号按 FL、FR、RL、RR 排列。JP{bus} 只在本板位于该总线末端时接通。")
            notes.append("P07 · 每路 FDCAN 的两个接收 FIFO 各容纳 3 帧。四轮集中回报须配置过滤、及时出队并检查丢帧。")
            if spec.get("data_bitrate"):
                notes.append("数据段速率仅适用于支持 CAN FD 位速率切换的全网节点，bench-v1 短帧模拟不验证高速物理链路。")
        notes.append("须按驱动手册逐项确认反馈能力。bench-v1 仅用于协议联调。")
    elif mode:
        issues.append("mode 应为 can、uart 或 pwm。")
    if not questions:
        if not (c["payload_kg"]<=c["mass_kg"] and c["efficiency"]<=1 and c["grade_deg"]<90
                and c["battery_min_v"]<=c["battery_max_v"]<=c["transient_v"]
                and c["motor_a"]<=c["stall_a"] and c["driver_cont_a"]<=c["driver_peak_a"]):
            issues.append("请修正质量、坡度、效率、电压或电流上下界。")
        theta=radians(c["grade_deg"])
        force=c["mass_kg"]*(c["accel_mps2"]+9.81*(sin(theta)+c["rolling"]*cos(theta)))
        peak=4*c["stall_a"]+c["electronics_peak_a"]
        results.update(wheel_rpm=60000*c["speed_mps"]/(pi*c["wheel_mm"]),
                       torque_nm=force*c["wheel_mm"]/8000/c["efficiency"],
                       peak_a=peak,drop_mv=peak*c["shunt_mohm"],heat_w=peak**2*c["shunt_mohm"]/1000)
        for need,limit,reason in [
            (results["wheel_rpm"],c["rated_wheel_rpm"],"带载转速"),
            (results["torque_nm"],c["rated_wheel_nm"],"单轮直线转矩"),
            (c["transient_v"],c["driver_max_v"],"驱动耐压"),
            (c["motor_a"],c["driver_cont_a"],"驱动持续电流"),
            (c["stall_a"],c["driver_peak_a"],"驱动峰值电流"),
            (c["transient_v"],36,"INA226 共模工作电压"),
            (results["drop_mv"],81.9175,"INA226 正向差分量程"),
            (results["heat_w"],c["shunt_w"],"分流器峰值发热")]:
            if need>limit:
                issues.append(f"{reason}超限，需求 {need:.3f}，可用 {limit:.3f}。")
    costs=c.get("costs_cny",{})
    if isinstance(costs,dict) and costs and isinstance(c.get("reused"),list):
        if not {"dock","core"}<=costs.keys() or any(k not in costs for k in c["reused"]) or any(
            not isinstance(v,list) or len(v)!=2 or not positive(v[0]) or not positive(v[1],True) for v in costs.values()):
            issues.append("成本表缺项或复用清单有未知项。")
        else:
            amounts={k:n*price for k,(n,price) in costs.items()}
            dock=amounts.pop("dock")
            add=sum(v for k,v in amounts.items() if k not in c["reused"])
            total=add+(0 if "dock" in c["reused"] else dock)
            results.update(chassis_cny=sum(amounts.values()),dock_cny=dock,additional_cny=add,with_debug_cny=total)
            if positive(c.get("budget_cny"),True):
                results["budget_remaining_cny"]=c["budget_cny"]-total
                if total>c["budget_cny"]:
                    issues.append("含调试底板的新增预算不足，先核对复用项和报价。")
    else:
        questions.append("补齐整车和调试底板的数量及单价估算。")
    return dict(questions=questions,issues=issues,notes=notes,
                calculated={k:round(v,4) for k,v in results.items()},confirmed=c.get("confirmed") is True)


def summary(c):
    a=assess(c)
    lines=["# 四轮差速底盘选型初筛", "",
           "状态 · "+("存在待解决项" if a["questions"] or a["issues"] else "静态初筛通过")+
           ("，配置已标记确认" if a["confirmed"] else "，用户尚未确认"),
           "", "按 FL / FR / RL / RR 记录。成本采用输入估价，未询价。", ""]
    if a["questions"]:
        lines.extend(["## 优先追问",""]+["- "+s for s in a["questions"][:4]]+[""])
        remaining=len(a["questions"])-4
        if remaining>0:
            lines.extend([f"另有 {remaining} 项待核实。先回答这一组，再运行 select。",""])
    for k,title in [("issues","需调整"),("notes","适用案例与边界")]:
        if a[k]:
            lines.extend(["## "+title,""]+["- "+s for s in a[k]]+[""])
    if a["calculated"]:
        lines+=["## 核算","","|项目|估算值|","|---|---:|"]+[f"|{k}|{v}|" for k,v in a["calculated"].items()]
    if a["questions"] and not c.get("mode"):
        return "\n".join(lines)+"\n"
    core=("|主控|STM32G0B1VET6，LQFP100，512 KB Flash，两路原生 FDCAN|同封装 VCT6 容量 256 KB。换用前核对固件空间、订货号、引脚和报价|",
          "|车身运动|LSM6DS3TR-C 走 SPI|可评估 ICM-42688-P，替换前核对引脚、焊盘、价格和寄存器|",
          "|输入监测|INA226 加四端分流器，适用于当前低压范围|高压可评估 INA228，须复核封装、引脚、量程和寄存器|")
    lines+=["","## 候选方案","",f"当前驱动候选为 {c.get('driver') or '待定'}。只在电机类型、接口和电气额定值都匹配时考虑复用。",
            "", "|功能|参考选择|备选与取舍|","|---|---|---|",
            "|驱动|有刷 PWM 可评估每轮一块 MD10C R3，轮速另采|两块双通道 RoboClaw 2x15A 可减少控制器数量，串口应答和编码器参数需重配。CAN 伺服需按电机与厂商协议另选|",
            *core,
            "|无线调试|Pico W 底板，四个 JST-XH 五针口，J5 输入稳压 5 V|两路硬件 UART，另两路依赖 PIO 和 DMA。用 `wifi` 比选模块，用 `link` 核对负载和串口占用|",
            "|升级维护|Core J4 经 PD0、PD1 连接 ROM FDCAN1|核对启动选项与 JP4，需支持 AN5405 的外部主机和 CAN FD 适配器，保留 SWD 救援|",
            "", "样例采用原单车估价。新增四路缓冲、配套线束、外接电源和烧录适配器应另行询价。",
            "", "计算仅覆盖直行均载。另核打滑转向、重心、驱动峰值持续时间、回生、布线压降和热降额。"]
    return "\n".join(lines)+"\n"
