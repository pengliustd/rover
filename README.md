# Rover · 四轮差速智能移动底盘

[查看交付物与运行说明](output/README.md) · [离线 3D 装配](output/hardware/3D.html) · [电气接口](output/docs/接口.md) · [验证记录](output/docs/验证.md)

工程保留一套 [STM32G0B1VET6 核心板](output/hardware/Core/Core.eprj3)与 [Pico W 调试底板](output/hardware/Dock/Dock.eprj3)，两板均为四层。核心板有两路 FDCAN、四路正交编码器和四路 PWM。历史由 Git 管理。样例参数尚未确认，硬件未打样。

- [skills](skills/rover-project/SKILL.md) 存放任务书、对话要点、电气定义、工具和测试。
- [output](output/README.md) 存放当前工程、BOM、审查资料、演示及宣传素材。

## Wi-Fi 多板调试与 CAN 维护

Dock 集成 Pico W，J5 外接稳压 5 V。四个 JST-XH 五针口各接一块 Core，前两路用硬件串口，后两路依赖 PIO 和 DMA。可同时监看，运动控制独占一路。Core J4 是独立的三针原厂 CAN FD 维护口。

[线束示意](output/hardware/JST-harness.svg) · [端口清单](output/hardware/JST-harness.csv) · [Wi-Fi 选型](skills/rover-select/references/wifi.md) · [四口联调](skills/rover-bench/references/多板串口.md) · [CAN 升级](skills/rover-bench/references/CAN升级.md)

```powershell
.\skills\rover.cmd wifi --dock
.\skills\rover.cmd link --count 4 --ma 250
.\skills\rover.cmd can-check --help
```

## 仅凭 skills 恢复

把完整 `skills/` 复制到空目录，在该目录运行 `.\skills\rover.cmd restore`。已有硬件目录时命令会停止。无需移走当前工程即可运行 `.\skills\rover.cmd portable`，在临时目录验证复建。加 `--reroute` 可验证从零布线。

当前工程直接运行 `.\skills\rover.cmd check` 做 Python 回读。有嘉立创专业版时运行 `.\skills\rover.cmd check --preview --fill` 核对原生 DRC、铺铜、装配和制造数据。详见[迁移与恢复](skills/rover-project/references/迁移.md)、[嘉立创技能来源](skills/rover-project/references/嘉立创技能来源.md)和[项目内 Python](skills/runtime/README.md)。
