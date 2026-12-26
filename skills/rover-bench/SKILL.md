---
name: rover-bench
description: 运行四轮差速底盘的七个验证案例，复现节点掉线、串口反馈、PWM 编码器分支、IMU 方向和静止功耗事件，比较功率计与车载 CSV 日志。
---

以 [复现表](../../output/docs/验证.md) 为记录模板，标明宿主、Git 提交、实物板号、固件与接线。分开记录软件仿真、EDA 检查、台架与装车四类证据。

## 软件与固件范围

- 在根目录运行 `./skills/rover.cmd test` 和 `./skills/rover.cmd console`。查看每轮目标与反馈、故障和时间戳。测不到的通道保留空值，失联轮不能填零并据此判断静止。
- [Core](../../output/hardware/Core) 使用 STM32H723，固件尚未移植。[drive.py](firmware/drive.py) 只用于软件模拟和 bench-v1 协议参考。旧 Pico 核心板程序可从 Git 查阅，不能烧录到本工程。移植时以 [rover.h](../../output/hardware/rover.h) 中的引脚和位时序为准。按 FL、FR、RL、RR 顺序，PWM 依次对应 TIM1 的 CH1、CH3、CH2、CH4，正交编码器依次对应 TIM4、TIM2、TIM3、TIM8。
- [Dock](../../output/hardware/Dock) 的 Pico W 用 [dock.py](firmware/dock.py) 做 MicroPython 桥接原型。仅在隔离实验网络中用作底板的 main.py，在设备本地另建 wifi_local.py 写入 SSID、PASSWORD，不提交凭据。GP0 发、GP1 收，115200 8N1。TCP 8766 为无鉴权单客户端明文连接。调试底板和车载上位机不可同时驱动 J1。

## 首次上电计划

1. 核对[接口](../../output/docs/接口.md)，断开动力，架空车轮，保留独立动力急停。先量 5 V、3.3 V 对地电阻。J2 接稳压 5 V，初次限流可从 100 mA 起，触发限流先断电排查。测 Core 的 TP1、TP2，预期分别是 5 V 和 3.3 V。用 SWD 读芯片标识，测试程序点亮 RUN 灯。
2. 禁止驱动输出。确认 TP5 为高、PWM 与方向输出为低。断开和闭合 J18 各检查一次。动力断开时再测试软件请求使能及开路关断，PB11 与 TP5 应一致。J18 常闭触点只控制 PWM 缓冲器，不能切断动力或阻断 CAN、UART 指令。
3. 依次验证三路 CAN 内部回环和外部收发、四路编码器方向、IMU 标识和 INA226 读数。按驱动手册适配协议，验证看门狗、丢包停机和独立急停。不得直接把 bench-v1 用于真实驱动。

## 日志复核

从 CSV 定位事件前后同一窗口，比较四轮、IMU 和 V×I。对功率计时间基准做偏移校准后运行 `./skills/runtime/python/python.exe -IB -X utf8 skills/rover-bench/scripts/compare_power.py output/logs/rover.csv output/logs/meter.csv --offset 0`。记录误差、间隙、量程与恢复条件。新的验证事实按[案例格式](../rover-select/references/cases.md)追加，附原始文件索引和适用范围。
