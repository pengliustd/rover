---
name: rover-select
description: 为四轮差速车追问关键参数，评估电机驱动与编码器复用、主控和 IMU 候选、输入功率测量范围、整车及增量费用。适用于从已有部件推导选型、改需求或准备 A1、A0 配置。
---

在仓库根操作。Windows 用 `./skills/rover.cmd`，其他平台用 `python3 -B skills/rover.py`。把用户已知条件写到 skills/rover-select/examples 下的独立 JSON，并将来源与已确认的决定同步到[对话记录](../rover-project/references/对话记录.md)。空对象也可交给 `select 配置.json`。字段单位见 [指南](references/selection.md)，不要把 bench.json 的示例参数默认为用户参数。

1. 先确认电机类型和供电上限、驱动持续与堵转能力、是否必须取得每轮实速。按 select 的 questions 分组补问，只问会改变当前判断的几项。没有驱动时先给适配范围和候选，等候选明确再填额定值。
2. 对照 issues，给出复用、补件和替换三类清单。每项附证据来源、条件、备选、估价差及未验证项。匹配 [经验条目](references/cases.md) 时标记证据等级。将总质量与有效载荷、编码器原始线数与轮端 CPR、额定与空载转速分开。
3. 报告总价、底板价、复用后新增及预算差。向用户展示候选具体版本、外接器件、母线测量边界、三种模式的反馈差异和风险。只有用户确认后才把对应配置副本的 confirmed 改为 true。参数变化要重新核实受影响的结论。
4. 用 platform 选板型，`h723-a1` 为 STM32H723 核心板，缺省为 A0。A1 接受 3.3 V 或 5 V 的驱动电平与编码器，以及 125k 至 1M 的 CAN 速率，起点是 [bench-a1.json](examples/bench-a1.json)。确认后交给 rover-eda。换主控、传感器或接口要同步改板和固件，不要把更换配置文字当作完成替代设计。
