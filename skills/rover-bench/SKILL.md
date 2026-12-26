---
name: rover-bench
description: 联调 STM32G0B1 底盘、Pico W 四口无线底板与 CAN 维护接口。复现节点掉线、串口反馈、PWM 编码器、IMU 方向和静止功耗事件，比较功率计与车载 CSV 日志。
---

以 [复现表](../../output/docs/验证.md) 为记录模板，标明宿主、Git 提交、实物板号、固件与接线。分开记录软件仿真、EDA 检查、台架与装车四类证据。

## 软件与固件范围

- 在根目录运行 `./skills/rover.cmd test` 和 `./skills/rover.cmd console`。查看每轮目标与反馈、故障和时间戳。测不到的通道保留空值，失联轮不能填零并据此判断静止。
- [Core](../../output/hardware/Core) 使用 STM32G0B1，固件尚未移植。[drive.py](firmware/drive.py) 只用于软件模拟和 bench-v1 协议参考。按[移植与联调清单](references/g0b1.md)核时钟、PWM、编码器和两路 FDCAN。引脚和位时序以同次生成的 [rover.h](../../output/hardware/rover.h) 为准，切勿使用旧工程的启动文件或配置。
- [Dock](../../output/hardware/Dock) 的 Pico W 用 [dock.py](firmware/dock.py) 和 [pio_uart.py](firmware/pio_uart.py) 做四路串口桥接原型。先读[多板串口、供电与验收](references/多板串口.md)，核对直通线和电源预算。J1 至 J4 对应 TCP 8766 至 8769。可同时看四板，运动指令独占一路。只连隔离实验网络。不得将车载上位机和 Dock 同接一个 Core 的 J1。
- 固件维护先读 [CAN 升级](references/CAN升级.md)。Core J4 是 CAN1，Dock J4 是第四路串口。维护时先断动力和 J18，断开板间线束、SWD 和可能抢占引导的其他接口，Core J2 单独供电。升级使用独立 CAN FD 适配器。

## 首次上电计划

1. 核对[接口](../../output/docs/接口.md)，断开动力，架空车轮，保留独立动力急停。先量 5 V、3.3 V 对地电阻。单独验证 Core 时拔下板间线束，JP4 断开，J2 接稳压 5 V，初次限流可从 100 mA 起，触发限流先断电排查。测 Core 的 TP1、TP2，预期分别是 5 V 和 3.3 V。用 SWD 读芯片标识，测试程序点亮 RUN 灯。
2. 禁止驱动输出。确认 Core TP5 为高、PWM 与方向输出为低。断开和闭合 J18 各检查一次。动力断开时再测试 PE12 开漏请求使能及开路关断，PE14 与 TP5 应一致。J18 常闭触点只控制 PWM 缓冲器，不能切断动力或阻断 CAN、UART 指令。
3. 依次验证 CAN1、CAN2 内部回环和外部收发，再核四路编码器方向、IMU 标识和 INA226 读数。按驱动手册适配协议，验证看门狗、丢包停机和独立急停。不得直接把 bench-v1 用于真实驱动。

## 日志复核

从 CSV 定位事件前后同一窗口，比较四轮、IMU 和 V×I。对功率计时间基准做偏移校准后运行 `./skills/runtime/python/python.exe -IB -X utf8 skills/rover-bench/scripts/compare_power.py output/logs/rover.csv output/logs/meter.csv --offset 0`。记录误差、间隙、量程与恢复条件。新的验证事实按[案例格式](../rover-select/references/cases.md)追加，附原始文件索引和适用范围。
