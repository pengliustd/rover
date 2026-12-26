---
name: rover-bench
description: 运行四轮差速底盘的七个验证案例，复现节点掉线、串口反馈、PWM 编码器分支、IMU 方向和静止功耗事件，比较功率计与车载 CSV 日志。
---

以 [复现表](../../output/docs/验证.md) 为记录模板，标明 Codex 或 Claude Code、板号、固件与接线。分开记录软件仿真、EDA 检查、台架与装车四类证据。

- 无硬件时运行 `python3 -B skills/rover.py test` 和 `python3 -B skills/rover.py console`。查看每轮目标与反馈、故障和时间戳。测不到的通道保留空值。模拟掉线时不能把失联轮填零并判断静止。
- 有实机时先核对 [接口](../../output/docs/接口.md)。在架空、可断动力且有独立急停的台架上核对极性与看门狗。保持 ARMED 为 False 进行传感器检查。bench-v1 需适配真实驱动后才允许作为电机指令。调试底板和车载上位机不可同时驱动 J1。
- 从 CSV 定位事件前后同一窗口，比较四轮、IMU 和 V×I。对功率计时间基准做偏移校准后运行 `python3 skills/rover-bench/scripts/compare_power.py output/logs/rover.csv output/logs/meter.csv --offset 0`。记录误差、间隙、量程与恢复条件，上报现象和证据，不代替上层做原因判决。
- 新的验证事实按 [案例格式](../rover-select/references/cases.md) 追加，附原始文件索引和适用范围。
