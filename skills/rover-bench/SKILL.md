---
name: rover-bench
description: 运行四轮差速底盘的七个验证案例，复现节点掉线、串口反馈、PWM 编码器分支、IMU 方向和静止功耗事件，比较功率计与车载 CSV 日志。
---

以 [复现表](../../output/docs/验证.md) 为记录模板，标明 Codex 或 Claude Code、板号、固件与接线。分开记录软件仿真、EDA 检查、台架与装车四类证据。

- 无硬件时运行 `python3 -B skills/rover.py test` 和 `python3 -B skills/rover.py console`。查看每轮目标与反馈、故障和时间戳。测不到的通道保留空值。模拟掉线时不能把失联轮填零并判断静止。
- 有实机时先核对 [接口](../../output/docs/接口.md)。在架空、可断动力且有独立急停的台架上核对极性与看门狗。保持 ARMED 为 False 进行传感器检查。bench-v1 需适配真实驱动后才允许作为电机指令。调试底板和车载上位机不可同时驱动 J1。
- A1 首次上电按这个顺序，每步正常再继续。先量 5 V、3.3 V 对地电阻。J2 接限流 100 mA 的 5 V 电源，TP1、TP2 分别应为 5 V 和 3.3 V。再接 SWD 读芯片标识，点亮 RUN 灯。然后确认 TP5 为高且驱动信号为零，断开和闭合 J18 各看一次。最后依次验证三路 CAN 的内部回环与外部收发、四路编码器方向、IMU 标识和 INA226 读数。接口与限制见 [A1 接口](../../output/docs/接口-A1.md)。
- A1 固件尚未移植，firmware 目录里的 MicroPython 程序只适用于 A0 的 Pico。移植时引脚和 FDCAN 位时序取自 output/hardware/A1/rover_a1.h，不要手抄。
- 从 CSV 定位事件前后同一窗口，比较四轮、IMU 和 V×I。对功率计时间基准做偏移校准后运行 `python3 skills/rover-bench/scripts/compare_power.py output/logs/rover.csv output/logs/meter.csv --offset 0`。记录误差、间隙、量程与恢复条件，上报现象和证据，不代替上层做原因判决。
- 新的验证事实按 [案例格式](../rover-select/references/cases.md) 追加，附原始文件索引和适用范围。
