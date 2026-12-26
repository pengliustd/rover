# Rover 调试底板的 Wi-Fi 选型

## 现成底板如何联网

当前 Dock 的 U1 是 **Raspberry Pi Pico W**。它是一块已集成 RP2040、CYW43439、2.4 GHz 天线、稳压器及 USB 的开发板。Dock 的 PICO40 提供双排 2.54 mm 通孔焊位，装配须实际装上带无线功能的 W 型号。普通 Pico 和 Pico 2 没有这一路无线功能。U1 占位和 3D 显示不能证明已焊装或联网成功。

- **供电和线束。** [Dock J5](../../rover-eda/scripts/boards.py) 外接稳压 5 V，经 F5 和 D6 到 Pico W 的 VSYS。J1–J4 每口用一条 JST-XH 5P、2.50 mm、1 对 1 直通线连接一块 Core 的 J1。1–5 脚依次为 5 V、GND、Core TX、GND、Core RX，5 V 由 Dock 送往 Core。UART 是 3.3 V 逻辑。线束不交叉，不用杜邦线直插。Pico W 自身 USB 不能替代 J5 给四个口供电。
- **四路原型。** [MicroPython 桥接](../../rover-bench/firmware/dock.py)以 STA 模式入网，每路 115200、8N1，各接一个 TCP 客户端。目标是最多同时监看四块 Core，同一时刻仅一口可控制运动。J3/J4 依赖[可编程 IO 和 DMA 驱动](../../rover-bench/firmware/pio_uart.py)及对应运行时，初始化失败时只开放 J1/J2。四路并发吞吐与 Wi-Fi 资源共用待实机验证。

|Dock 接口|Pico W 发送 / 接收|实现|TCP 端口|
|---|---|---|---|
|J1|GP0 / GP1|UART0|8766|
|J2|GP4 / GP5|UART1|8767|
|J3|GP8 / GP9|PIO，接收用 DMA|8768|
|J4|GP12 / GP13|PIO，接收用 DMA|8769|

- **用途。** Wi-Fi 凭据只放在设备上。桥接协议没有鉴权或加密，仅用于隔离实验网络，不承担电机急停或实时闭环。两条 FDCAN 在 Core 的 STM32G0B1 和 Core J4、J5 上，不经过 Dock。改做独立 Wi-Fi/CAN 网关才筛选 TWAI 或 CAN FD。
- **如何取舍。** 沿用当前四口方案先选 Pico W。若另做单口紧凑样机，可评估 ESP32-C3-MINI-1。需要 USB OTG 可看 S3，要求 2.4 GHz Wi-Fi 6 可比较 C6 和 C5，要求 5 GHz 则优先看 C5。**除 Pico W 外均按候选处理**。保留四口时需逐一验证独立全双工通道、并发缓存、中断和下载口占用，必要时增加多路 UART 扩展芯片。

## 用本地清单筛选

仓库根目录运行以下命令。也可直接用 Python 3.10+ 执行 `python3 -B skills/rover-select/scripts/wifi.py`，参数相同。工具只读取[结构化清单](wifi.json)和可选的本地报价，不访问网络，也不更改 BOM 或设计配置。

```powershell
.\skills\rover.cmd wifi --dock
.\skills\rover.cmd wifi --search 安信可 --form module
.\skills\rover.cmd wifi --form module --antenna onboard --max-size 17 25 --supply 3.3
.\skills\rover.cmd wifi --wifi6 --band 2.4 --can classic --current-ma 500
.\skills\rover.cmd wifi --band 5 --can fd --antenna external --json
```

筛选条件取交集。`--dock` 只表示当前设计选中，`--form board` 指完整开发板，`--form module` 指插针或贴片模组。`--supply` 是送到指定供电脚的电压，Pico 按 VSYS 输入范围比较，Dock J5 仍须使用 5 V。`--current-ma` 指专供无线器件的电源能力，排除没有明确最低值的资料项。实际选型还要扣除其他负载，留发射突发和温升余量。`--max-size` 按清单的标称宽、长分别比较，不自动旋转，不包含公差、天线净空、线缆或安装件。筛选不能证明四口并发可用。

## 开发板和模组速查

表中尺寸单位 mm，供电能力一列表示厂商要求或建议的供电能力，不表示平均电流、静态功耗或实测峰值。除 Pico 的 VSYS 外，列出的模组均以 3.3 V 为标称供电，不能把 5 V 接上 VCC 或串口。供电范围和 GPIO 高低电平阈值分别核对。

|厂商与型号|类别与天线|标称宽×长|无线网络|输入电压及供电能力|芯片原生 CAN|
|---|---|---|---|---|---|
|[Raspberry Pi Pico W](https://datasheets.raspberrypi.com/picow/pico-w-datasheet.pdf)|RP2040 开发板，板载|21×51|2.4 GHz，Wi-Fi 4|VSYS 1.8–5.5 V，负载待核|无|
|[Raspberry Pi Pico 2 W](https://datasheets.raspberrypi.com/picow/pico-2-w-datasheet.pdf)|RP2350 开发板，板载|21×51|2.4 GHz，Wi-Fi 4|VSYS 1.8–5.5 V，负载待核|无|
|[安信可 ESP-01S](https://docs.ai-thinker.com/esp8266/index.html)|ESP8266 插针模组，板载|14.4×24.6|2.4 GHz，Wi-Fi 4|3.0–3.6 V，>500 mA|无|
|[安信可 ESP-12F](https://docs.ai-thinker.com/esp8266/index.html)|ESP8266 贴片模组，板载|16×24|2.4 GHz，Wi-Fi 4|3.0–3.6 V，>500 mA|无|
|[安信可 Ai-WB2-12F](https://docs.ai-thinker.com/wb2/index.html)|BL602 贴片模组，板载|16×24|2.4 GHz，Wi-Fi 4|2.7–3.6 V，建议 >500 mA|资料未确认|
|[涂鸦 CB3S](https://developer.tuya.com/en/docs/iot/cb3s?id=Kai94mec0s076)|BK7231N 贴片模组，板载|16×24|2.4 GHz，Wi-Fi 4|3.0–3.6 V，负载待核|资料未确认|
|[乐鑫 ESP32-WROOM-32E / 32UE](https://www.espressif.com/sites/default/files/documentation/esp32-wroom-32e_esp32-wroom-32ue_datasheet_en.pdf)|贴片，板载 / 外接|18×25.5 / 18×19.2|2.4 GHz，Wi-Fi 4|3.0–3.6 V，≥500 mA|1 路经典 TWAI|
|[乐鑫 ESP32-C3-MINI-1 / 1U](https://www.espressif.com/sites/default/files/documentation/esp32-c3-mini-1_datasheet_en.pdf)|贴片，板载 / 外接|13.2×16.6 / 13.2×12.5|2.4 GHz，Wi-Fi 4|3.0–3.6 V，≥500 mA|1 路经典 TWAI|
|[乐鑫 ESP32-S3-WROOM-1 / 1U](https://www.espressif.com/sites/default/files/documentation/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf)|贴片，板载 / 外接|18×25.5 / 18×19.2|2.4 GHz，Wi-Fi 4|3.0–3.6 V，≥500 mA|1 路经典 TWAI|
|[乐鑫 ESP32-C6-WROOM-1 / 1U](https://www.espressif.com/sites/default/files/documentation/esp32-c6-wroom-1_wroom-1u_datasheet_en.pdf)|贴片，板载 / 外接|18×25.5 / 18×19.2|2.4 GHz，Wi-Fi 6|3.0–3.6 V，≥500 mA|2 路经典 TWAI|
|[乐鑫 ESP32-C5-WROOM-1 / 1U](https://www.espressif.com/sites/default/files/documentation/esp32-c5-wroom-1_wroom-1u_datasheet_en.pdf)|贴片，板载 / 外接|18×27.5 / 18×21.2|2.4 和 5 GHz，Wi-Fi 6|3.0–3.6 V，≥600 mA|2 路 CAN FD|

清单中的 `parts` 每项为型号、天线、宽、长。日期、版本、数据手册及 ESP-IDF v6.0.1 的 `soc_caps.h` 链接随 `--json` 输出。核对 `SOC_TWAI_CONTROLLER_NUM`、`SOC_TWAI_FD_SUPPORTED` 和相应芯片资料，例如 [ESP32-C5 芯片手册](https://www.espressif.com/sites/default/files/documentation/esp32-c5_datasheet_en.pdf)。`--can classic` 包含可处理经典帧的 FD 控制器，`--can fd` 排除只支持经典帧的 TWAI。每条物理总线还要核对引出 IO、收发器、防护、端接与驱动版本。资料未确认的能力不纳入对应条件的结果。

Ai-WB2-12F 规格书 V1.1.3 表 1 列出 ≥500 mA，表 6 的 8 脚 VCC 则建议 >500 mA。筛选时保守采用表 6 建议。ESP-12F、Ai-WB2-12F 和 CB3S 虽然标称宽长相同，资料中的引脚编号、启动条件和串口安排各有区别，必须以封装图和实际焊盘逐一核对。

## 采购、改板与验证

1. **先锁接口。** 核 UART 电平、TX/RX、波特率、启动日志、固件下载和复位电路。默认固件可能使用 AT 指令或厂商协议。核实本地 TCP 多路服务、指令校验、运动互斥与可靠重连。Pico 2 W 需 RP2350 对应固件及新的 PIO 与 DMA 适配。CB3S 的用户串口是 UART1，不能把日志口当数据口。
2. **核电源。** 为贴片方案规划独立稳压、去耦及上电时序。按 J5 总输入、四路端口和线束压降分别核算，计入无线发射和 Core 启动余量。不能把四个分支 PTC 的额定值相加当作整板带载能力。用示波器记录冷启动、连接 AP、连续发射及电机干扰时的最低电压、复位原因和峰值电流，核查各板分别断电时的倒灌。
3. **核天线。** 当前 Pico W 天线在远离 USB 端的短边，按[布局说明](../../rover-eda/references/layout.md)保留四层避铜与机构净空。更换板载天线时按新厂商图纸重画所有净空区，避开金属底盘、电池、轮毂及线束。外接天线还要核对插座、馈线、阻抗、弯折半径、天线增益和当地认证，C5 外接款需确认连接器或 ANT2 具体版本。不能沿用旧封装和旧禁布尺寸。
4. **比较总成本。** 确认 Flash、PSRAM、温度等级、天线后缀、含税阶梯报价及库存。每台外围费计稳压、USB/下载、排针或贴装、天线及线缆、测试和许可。固定费计改板、打样、固件适配及射频验证。工具默认不设任何价格。使用 `--quotes 本地报价.json` 时只比较有报价的型号，整批费用按 `quantity × (module_cny + support_cny) + setup_cny` 升序排列。JSON 根对象含正整数 `quantity` 和对象 `prices`，后者以清单中的完整型号为键，每个值含上述三个非负金额，单位元。记录供应商、日期、最小起订量和真实订货后缀。既有底板预算含 U1，替换时用新整板费用更新，避免重复计费。
5. **验证迁移。** 复核 Dock J1–J5、线束、孔位、USB 插拔方向、装配高度与天线避让。更换模块需重新生成封装、原理图、PCB、BOM 与模型，再运行 Python 和嘉立创检查。在隔离网络先逐口回环，再测试四口同时监看、互斥控制及电机噪声下的吞吐、延迟、丢包、断网停车与重连。记录实际路由器频段、信道、距离、姿态和日志。选型清单不代表整板已通过无线或机械验证。
