"""Validate both cable ends and estimate electrical and serial margins before a bench trial."""
import csv
from math import isfinite
from pathlib import Path
import boards

SIGNALS=("5V","GND","CORE_TX","GND","CORE_RX")
BAUD=115200
PORTS=((0,1),(4,5),(8,9),(12,13))

def wiring(core=None,dock=None):
    """Check by physical pad number, including both directions through the powered buffers."""
    c={p.ref:p for p in (boards.core()[2] if core is None else core)}
    d={p.ref:p for p in (boards.dock()[2] if dock is None else dock)}
    def check(board,ref,nets,part=None):
        p=board[ref]
        if tuple(n for _,n in p.pins)!=tuple(nets) or (part and p.value!=part):
            raise ValueError(f"{'Core' if board is c else 'Dock'} {ref} 器件或脚序不匹配")
    def connector(board,ref,nets):
        check(board,ref,nets,"B5B-XH-A(LF)(SN)")
        p=board[ref]
        if (p.package!="XH5" or tuple(k for k,_ in p.pins)!=SIGNALS or
                [v[0] for v in boards.lands(p.package)]!=[-5,-2.5,0,2.5,5]):
            raise ValueError(ref+" JST-XH 5P 脚号或间距错误")
    connector(c,"J1",("LINK_5V","GND","HOST_TX","GND","HOST_RX"))
    check(c,"U12",("LINK_5V","GND","5V","","","5V"),"LM66100DCKR")
    check(c,"D6",("HOST_RX","HOST_TX","GND"))
    check(c,"R8",("M_HOST_TX","HOST_TX"),"100R")
    check(c,"R9",("M_HOST_RX","HOST_RX"),"100R")
    if c["U1"].pins[32:34]!=[("PC4","M_HOST_TX"),("PC5","M_HOST_RX")]:
        raise ValueError("Core USART1 TX/RX 方向错误")
    check(d,"J5",("VIN5","GND"),"B2B-XH-A(LF)(SN)")
    check(d,"F5",("VIN5","BUS5"),"PTC 2A")
    check(d,"D6",("VSYS","BUS5"),"SS34")
    if d["U1"].pins[38:]!=[("VSYS","VSYS"),("VBUS","")]:
        raise ValueError("Dock VSYS 或 USB VBUS 连接错误")
    rows=[]
    for i,(tx,rx) in enumerate(PORTS,1):
        tag="" if i==1 else f"_{i}"
        supply=f"PORT{i}_5V"
        a,b="HOST_TX"+tag,"HOST_RX"+tag
        nets=(supply,"GND",a,"GND",b)
        connector(d,f"J{i}",nets)
        check(d,f"F{i}",("BUS5",supply),"PTC 0.75A")
        check(d,f"D{i}",(b,a,"GND"))
        v=f"V{i}_3V3"
        check(d,f"U{2*i}",(supply,"GND",supply,"",v),"TLV75533PDBVR")
        check(d,f"U{2*i+1}",(f"IN{i}","GND","P_TX"+tag,f"OUT{i}",v,"P_RX"+tag),"SN74LVC2G17DBVR")
        check(d,f"R{i}1",(a,f"IN{i}"),"100R")
        check(d,f"R{i}2",(b,f"OUT{i}"),"100R")
        gpio=dict(d["U1"].pins)
        if (gpio[f"GP{tx}"],gpio[f"GP{rx}"])!=("P_TX"+tag,"P_RX"+tag):
            raise ValueError(f"Dock J{i} 与桥接 GPIO 不匹配")
        for pin,(signal,net) in enumerate(zip(SIGNALS,nets),1):
            target={1:"U12 VIN",2:"GND",3:"PC4",4:"GND",5:"PC5"}[pin]
            source={1:f"F{i}",2:"GND",3:f"GP{rx} RX",4:"GND",5:f"GP{tx} TX"}[pin]
            rows.append((f"J{i}",pin,net,source,signal,"J1",pin,target,8765+i))
    return rows

def export(root):
    rows=wiring()
    with (Path(root)/"JST-harness.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow(("Dock","Pin","Dock_net","Dock_endpoint","Signal","Core","Core_pin","Core_endpoint","TCP"))
        w.writerows(rows)
    (Path(root)/"JST-harness.svg").write_text(drawing(rows),encoding="utf8",newline="\n")

def drawing(rows):
    """Numbered functional drawing. Do not infer connector orientation from the page."""
    svg=['''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 676" width="1120" height="676">
<title>Rover · JST-XH 5P 线束与端口分配</title>
<style>text{font:18px 'Microsoft YaHei',sans-serif;fill:#16333d}.h{font-size:30px;font-weight:700}.b{font-weight:700}.s{font-size:16px;fill:#335663}.mid{text-anchor:middle}.on{fill:white;font-weight:700}</style>
<rect width="1120" height="676" fill="#f5f9f8"/>
<text x="44" y="55" class="h">JST-XH 五芯直通线束</text>
<text x="1074" y="51" text-anchor="end" class="s">ROVER   /   2.50 mm   /   3.3 V UART   /   115200 8N1</text>
<rect x="44" y="83" width="1032" height="321" rx="14" fill="#fff" stroke="#c5d9d8"/>
<text x="76" y="126" class="b">Dock · J1–J4 任选一口</text>
<text x="560" y="126" class="mid s">针脚编号示意，按壳体标记核对 1 脚</text>
<text x="1044" y="126" text-anchor="end" class="b">Core · J1</text>''']
    for i,(_,pin,_,_,signal,_,_,target,_) in enumerate(rows[:5]):
        y=171+46*i
        col=("#c44035","#354451","#1379a0","#354451","#a97000")[i]
        name=("5 V  →","GND","←  CORE_TX","GND","CORE_RX  →")[i]
        dock=("保险丝输出","信号地","串口接收","信号地","串口发送")[i]
        svg.append(f'<text x="76" y="{y+6}">{dock}</text><text x="1044" text-anchor="end" y="{y+6}">{target}</text>'
                   f'<path d="M225 {y}H464 M656 {y}H895" stroke="{col}" stroke-width="4"/>'
                   f'<text x="560" y="{y+6}" class="mid b">{name}</text>')
        for x in (225,895):
            svg.append(f'<circle cx="{x}" cy="{y}" r="16" fill="{col}"/><text x="{x}" y="{y+6}" class="mid on">{pin}</text>')
    for i,(tx,rx) in enumerate(PORTS):
        x=44+262*i
        svg.append(f'<rect x="{x}" y="426" width="246" height="91" rx="10" fill="#dfeedf"/>'
                   f'<text x="{x+16}" y="462" class="b">J{i+1}  ·  TCP {8766+i}</text>'
                   f'<text x="{x+16}" y="494" class="s">GP{tx} 发 / GP{rx} 收  ·  {("UART"+str(i)) if i<2 else "PIO + DMA"}</text>')
    svg.append('''<text x="44" y="562" class="b">两端均用 XHP-5，1 对 1 压接。断电验线，禁止热插拔。每块 Core 只接一个口。</text>
<text x="44" y="599" class="s">Dock J5 外接稳压 5 V。试验预算每口 250 mA、单程不超过 30 cm。电机另供电，Pico W 的 USB 不给线束供电。</text>
<text x="44" y="636" class="s">J3、J4 依赖空闲 PIO 和 DMA。Core J4 是独立的三针 CAN FD 维护口。软件升级前拆掉这条五芯线。</text>
</svg>''')
    return "\n".join(svg)+"\n"

def budget(count=4,ma=250,length=.3,source=5.,size=400,hz=10,common=.09,branch=.32):
    """Initial 22 AWG short harness envelope. Resistances are estimates, replace with hot measurements."""
    if type(count)!=int or not 1<=count<=4:
        raise ValueError("底板只提供 1–4 个独立端口")
    if any(not isfinite(x) or x<=0 for x in (ma,length,source,size,hz,common,branch)):
        raise ValueError("电流、线长、电压、帧长、频率和电阻必须是有限正数")
    amps=ma/1000
    total=.5+4*.01+amps*count
    # One outgoing and one return wire, even if only one of the two grounds carries the current.
    v=source-total*common-amps*(branch+2*.0535*length)
    rate=size*hz
    load=rate*10/BAUD
    fail=[]
    if not 4.75<=source<=5.25: fail.append("J5 必须使用受控的 5 V 电源")
    if length>.3: fail.append("超过 30 cm 短线束假设，需重新做信号完整性试验")
    if ma>250: fail.append("超过每口 250 mA 持续设计预算")
    if total>1.6: fail.append("超过总持续预算 1.6 A，2 A PTC 不能代替限流器")
    if v<4.6: fail.append("Core 5 V 轨低于 4.6 V 设计门槛，复查 CAN 供电")
    if load>.7: fail.append("串口单向占用超过 70% 设计门槛")
    return dict(amps=total,volts=v,rate=rate,total=rate*count,load=load,fail=fail)

def register(cmds):
    p=cmds.add_parser("link",help="校验 JST 两端脚序，估算四口供电与串口余量")
    for key,kind,default,note in (
            ("count",int,4,"核心板数量"),("ma",float,250,"单板含外设持续电流 mA"),
            ("length",float,.30,"单程线长 m，22 AWG"),("source",float,5.,"带载 J5 最低电压 V"),
            ("size",int,400,"单帧字节数，含 LF"),("hz",float,10,"每口帧率 Hz"),
            ("common",float,.09,"公共路径热态电阻 Ω"),("branch",float,.32,"每路不含线材热态电阻 Ω")):
        p.add_argument("--"+key,type=kind,default=default,help=f"{note}，默认 {default}")

def run(args):
    wiring()
    a=budget(**{k:v for k,v in vars(args).items() if k!="cmd"})
    print(f"每口 {BAUD} 8N1，遥测 {a['rate']:g} B/s，占 {a['load']:.1%}，合计 {a['total']:g} B/s。")
    print(f"预计 J5 总电流 {a['amps']:.3f} A，Core 5 V 轨 {a['volts']:.3f} V。")
    print("仅为设计估算。J3、J4 依赖 PIO 和 DMA，仍需验证网络吞吐、丢帧、启动瞬态及温升。")
    if a["fail"]: raise ValueError("、".join(a["fail"]))
