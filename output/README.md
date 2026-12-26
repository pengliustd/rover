# Rover · 当前交付物

[核心板工程](hardware/Core/Core.eprj3) · [调试底板工程](hardware/Dock/Dock.eprj3) · [交互式 3D](hardware/3D.html) · [两板八个铜层视图](hardware/layout.svg) · [验证记录](docs/验证.md)

## 只带 skills 到新目录

将整个 `skills` 文件夹复制到空目录，打开该目录的终端，执行下面一条命令。它会恢复两板、BOM、[主控 100 脚表](hardware/Core-pinout.csv)、[C 头文件](hardware/rover.h)、图纸、网页、STEP 示意模型和宣传素材。没有客户端时可离线生成，首次建立精简环境需要可用的完整 Python 3.10+。

```powershell
.\skills\rover.cmd restore
```

需要在恢复时一并生成原生铺铜与审查导出，可在全新目录直接运行 `restore --preview --fill`。已有硬件目录时改用 `check --preview --fill`。跨系统可用 `python3 -B skills/rover.py restore`。了解[迁移与独立复建](../skills/rover-project/references/迁移.md)。

## 用 Wi-Fi 调试多块核心板

底板使用 Pico W 和四个独立的 JST-XH 五针接口。J5 外接稳压 5 V。J1、J2 使用硬件串口，J3、J4 需 PIO 和 DMA。查看[接线图](hardware/JST-harness.svg)、[压接表](hardware/JST-harness.csv)、[部署与联调](../skills/rover-bench/references/多板串口.md)和[模块选型](../skills/rover-select/references/wifi.md)。

- `.\skills\rover.cmd wifi --dock` 查看现用板，去掉 `--dock` 列出所有 Wi-Fi 候选。
- `.\skills\rover.cmd link --count 4 --ma 250 --size 400 --hz 10` 核对线序并估算电流、压降和遥测占用。
- Core J4 是三针 CAN FD 维护口。首次装配核对启动选项，升级前断开动力和其他设备。见[原厂引导与镜像预检](../skills/rover-bench/references/CAN升级.md)。

## 在嘉立创 EDA 专业版看器件

关闭旧预览，打开上面链接对应的本地 `.eprj3` 文件。进入相应 PCB 后重新打开 **3D 预览**。首次从嘉立创系统库加载器件可能需要联网。不要将单独的 PCB 文件从工程目录拆出。没有网络时直接双击 [3D.html](hardware/3D.html)，可切换核心板、底板和JST 线束连接，旋转、缩放或点选位号。

|板卡|外形及电源层|图纸及清单|原生验证后生成的截图|
|---|---|---|---|
|[Core](hardware/Core/Core.eprj3)|100 × 76 mm，L2 地，L3 分区 3.3 V 和 5 V|[原理图](hardware/Core-schematic.svg) · [BOM](hardware/Core-BOM.csv)|`REVIEW_ONLY/Core-3D.png`|
|[Dock](hardware/Dock/Dock.eprj3)|132 × 76 mm，L2 地，L3 为 3.3 V，四层避让天线|[原理图](hardware/Dock-schematic.svg) · [BOM](hardware/Dock-BOM.csv)|`REVIEW_ONLY/Dock-3D.png`|

客户端使用系统库的匹配封装模型。离线网页与 [STEP 文件](hardware/models) 使用项目生成的简化模型。两种预览都用于观察摆放。插接高度、极性、器件本体和开孔仍须对照所购实物。测试点及未装选件没有器件外壳。

## 用项目内 Python 检查

在仓库根打开 PowerShell。首次启动自动从已安装的 Python 制作[精简环境](../skills/runtime/README.md)，不需要 pip。其他系统可用 Python 3.10+ 执行 `python3 -B skills/rover.py` 加相同参数。

```powershell
.\skills\rover.cmd check
.\skills\rover.cmd test
.\skills\rover.cmd probe
.\skills\rover.cmd check --eda
.\skills\rover.cmd check --preview
```

`check` 从文件回读两板。后三条命令需要本机嘉立创专业版客户端。`--eda` 在临时副本中重建铺铜，回读层叠、网表、3D 关联、DRC 和飞线。`--preview` 还会检查内外层 Gerber、钻孔、贴装和 STEP 装配并保存截图。审查文件在 `hardware/REVIEW_ONLY`，包含测试点和未装选件，不能直接下单或用作装配清单。

## 修改与复建

先用 Git 保留手工改动，再按[电路技能](../skills/rover-eda/SKILL.md)变更定义。当前只维护 `output/hardware` 一套，旧版请查 Git。`--replace` 会替换同名生成文件。需要试生成时用 `build trial --demo`，输出在忽略的 `output/.work/trial`。

```powershell
.\skills\rover.cmd select
.\skills\rover.cmd route
.\skills\rover.cmd build --demo --replace
.\skills\rover.cmd check --preview --fill
.\skills\rover.cmd test
```

`--demo` 使用未确认的[样例](../skills/rover-select/examples/bench.json)。实际参数通过[选型流程](../skills/rover-select/SKILL.md)确认后改用 `--config 文件路径`。只有布局或铜箔规则变化才要重跑 `route`。生成器写入铺铜边界，`--fill` 把客户端验证后的铺铜填充写回 PCB。

## 接口、调试与宣传

[参数快照](hardware/profile.json) · [选型计算](hardware/selection.md) · [电气与通信接口](docs/接口.md) · [MCU 引脚定义](hardware/rover.h) · [台架方法](../skills/rover-bench/SKILL.md)

核心板使用 STM32G0B1VET6，保留两条独立 CAN FD 总线，四台驱动器用节点编号区分。主控固件尚待移植，未打样。供电、载荷、轮径、传感器和协议是开发假设。实测和模拟记录分开。

运行 `.\skills\rover.cmd console --take`，按终端提示打开本地页面录制 45 秒模拟演示。按 [宣传分镜](media/分镜.md) 配合 [15 秒](media/rover-15s.srt)、[45 秒](media/rover-45s.srt) 或 [90 秒字幕](media/rover-90s.srt)。修改分镜后运行 `.\skills\rover.cmd subtitles`。
