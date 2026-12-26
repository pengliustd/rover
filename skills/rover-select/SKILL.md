---
name: rover-select
description: 为四轮差速车追问关键参数，评估电机驱动与编码器复用、主控、IMU、Wi-Fi 模组和无线开发板、输入功率测量范围、整车及增量费用。适用于从已有部件推导选型、改需求或准备 STM32G0B1 底盘配置。
---

在仓库根操作。Windows 用 `./skills/rover.cmd`，其他平台用 `python3 -B skills/rover.py`。把用户已知条件写到 skills/rover-select/examples 下的独立 JSON，并将来源与已确认的决定同步到[对话记录](../rover-project/references/对话记录.md)。空对象也可交给 `select 配置.json`。字段单位见 [指南](references/selection.md)，不要把 bench.json 的示例参数默认为用户参数。

1. 先确认电机类型和供电上限、驱动持续与堵转能力、是否必须取得每轮实速。按 select 的 questions 分组补问，只问会改变当前判断的几项。没有驱动时先给适配范围和候选，等候选明确再填额定值。
2. 对照 issues，给出复用、补件和替换三类清单。每项附证据来源、条件、备选、估价差及未验证项。匹配 [经验条目](references/cases.md) 时标记证据等级。将总质量与有效载荷、编码器原始线数与轮端 CPR、额定与空载转速分开。
3. 报告总价、底板价、复用后新增及预算差。向用户展示候选具体版本、外接器件、母线测量边界、三种模式的反馈差异和风险。只有用户确认后才把对应配置副本的 confirmed 改为 true。参数变化要重新核实受影响的结论。
4. 当前只维护 STM32G0B1 核心板与 Pico W 底板，`platform` 缺省为 `g0b1`。从 [start.json](examples/start.json) 收集需求，或用 [bench.json](examples/bench.json) 做开发演示。默认驱动电平、编码器供电均为 3.3 V，改 5 V 前按[接口](../../output/docs/接口.md)核对电平、焊接位置和耐压。确认后交给 rover-eda。换主控、传感器或接口时同步改板和固件，修订历史交由 Git 管理。
5. 双路 FDCAN 的选型先核总线数，再核节点、报文频率和集中回报。当前 `can.bus` 可设 1 或 2，四个轮位共用选定总线。复查[选型依据](references/selection.md)与[联调清单](../rover-bench/references/g0b1.md)。单独更新主控料号时，核对 Flash 容量、引脚、库存、报价及采购后缀。
6. 仅迁移 skills 时，优先保存[样例](examples/bench.json)及另存的已确认输入。运行 `./skills/rover.cmd select` 校验默认样例，或加自有配置路径。工程恢复时沿用同一份配置，按 [EDA 技能](../rover-eda/SKILL.md)生成。已确认的器件、报价、接线事实不要只存在 output 中。

## Wi-Fi 底板选型

先读[无线选型指南](references/wifi.md)。Dock 以 U1 的 Raspberry Pi Pico W 提供 Wi-Fi，J5 外接 5 V，J1–J4 分别用 JST-XH 5P 直通线连接 Core J1。各口送出 5 V，UART 逻辑为 3.3 V。用 `./skills/rover.cmd wifi --dock` 核对现用件，用 `./skills/rover.cmd wifi --form module --antenna onboard --supply 3.3` 查看贴片或插针候选。换模组先核四路独立串口、并发能力和电源，独立无线 CAN 网关才需核 TWAI、CAN FD 与外部收发器。

[离线工具](scripts/wifi.py)按[厂家资料清单](references/wifi.json)筛选，`--json` 输出来源、版本和规格。新增候选时区分开发板与模组、电源输入与逻辑电平、芯片支持与板上已接能力，未知参数留空并标注待核。更新后运行 [Wi-Fi 测试](../rover-project/tests/test_wifi.py)，核移植与采购风险，未经确认不更换底板器件。
