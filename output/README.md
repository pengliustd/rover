# Rover · 四轮差速智能移动底盘

从[任务书](../skills/rover-project/references/四轮差速智能移动底盘-项目目标简述.txt)出发，当前版本 A1 用 STM32H723VGT6 重做了核心板，带三路独立 CAN FD，并重做了配套底板。型号、价格和性能输入均待确认。**A1 通过了离线格式、网表与几何检查，还没有经过嘉立创客户端 DRC，没有打样，固件也未移植，请勿直接投板。** A0 保留作对照，现有固件和调试台演示仍基于 A0。

![A1 四层铜箔与底板，按工程文件绘制](hardware/A1/layout.svg)

## 先运行

Windows 在项目根打开 PowerShell。启动脚本优先调用相邻 pengskills 的 Python，不复制运行时。也可以使用系统 Python 3.10+。普通功能只用标准库。

```powershell
.\skills\rover.cmd select skills/rover-select/examples/start.json
.\skills\rover.cmd select
.\skills\rover.cmd check
.\skills\rover.cmd probe
.\skills\rover.cmd check A1 --eda
.\skills\rover.cmd console
```

`check` 离线复核 A1。`probe` 查找嘉立创客户端并导出本机格式定义，随后的 `--eda` 会重建铺铜并跑客户端 DRC。

打开 [本地调试台](http://127.0.0.1:8765)，调整线速度与角速度，按住发送，松手归零。选择 RR 模拟右后轮失联。停车后接入并移除模拟负载，观察 IDLE_POWER 和恢复，再导出 CSV。最近 36000 条数据保留在内存中。关闭前点“导出 CSV”，文件保存在 output/logs 并显示文件名。Ctrl+C 停止服务。

macOS、Linux 或已有 Python 的 Windows 用 `python3 -B skills/rover.py` 或 `python -B skills/rover.py` 替换 `.\skills\rover.cmd`。跨系统 CLI 需要本机安装嘉立创或 EasyEDA Pro 桌面版，代码按 4.1.128 接口实现。可用 ROVER_EDA 指定可执行文件。当前只在 Windows 上实际运行。

## 工程入口

|用途|入口|
|---|---|
|选型与案例|[参数样例](../skills/rover-select/examples/bench.json) · [计算与备选](../skills/rover-select/references/selection.md) · [经验依据](../skills/rover-select/references/cases.md) · [A1 估算](hardware/A1/selection.md)|
|A1 工程|[核心板](hardware/A1/Core/Core.eprj3) · [调试底板](hardware/A1/Dock/Dock.eprj3) · [原理图预览](hardware/A1/Core-schematic.svg) · [改版记录](hardware/A1/revision.md) · [BOM 与引脚头文件](hardware/A1/)|
|A0 对照|[核心板](hardware/A0/Core/Core.eprj3) · [调试底板](hardware/A0/Dock/Dock.eprj3) · [BOM、审查输出及报告](hardware/A0/)|
|编程和接线|[A1 接口与投板清单](docs/接口-A1.md) · [A0 接口与通信协议](docs/接口.md) · [MicroPython 固件](../skills/rover-bench/firmware/) · [A0 参数](hardware/A0/settings.py)|
|验收与复现|[七个案例和待测表](docs/验证.md) · [自动测试](../skills/rover-project/tests/test_rover.py) · [仪表比对](../skills/rover-bench/scripts/compare_power.py)|
|视频|[15、45、90 秒分镜与口播](media/分镜.md) · [字幕与录屏图](media/)|

打开工程时保留 .eprj3 同目录的 sch 和 pcb。A1 核心板 100 × 76 mm 四层，STM32H723VGT6 + 三路 TJA1051 + LSM6DS3TR-C + INA226。底板 132 × 76 mm 双层，Pico W 经 UART 桥接笔记本。外置分流器测整车输入，电机驱动、供电保护和实际编码器由车架方案决定。

## 同一套技能用于 Codex 和 Claude Code

仓库内 [AGENTS.md](../AGENTS.md) 和 [CLAUDE.md](../CLAUDE.md) 指向同一套 SKILL.md，无需安装全局技能。也可让宿主直接读取 [选型](../skills/rover-select/SKILL.md)、[电路](../skills/rover-eda/SKILL.md)、[联调](../skills/rover-bench/SKILL.md)。从[对话记录](../skills/rover-project/references/对话记录.md)接续历史要求。共享入口在 skills/rover.py，以下命令在仓库根执行。尚未在 Claude Code 上独立复验。

```powershell
# 复建到新目录，保留现有工程
.\skills\rover.cmd build replay --config skills/rover-select/examples/bench-a1.json --demo
.\skills\rover.cmd check output/hardware/replay --eda

# 需同步更新审查版 Gerber 和贴装坐标时
.\skills\rover.cmd check output/hardware/replay --preview

# 运行全部软件测试
.\skills\rover.cmd test
```

- 实际需求先复制 skills/rover-select/examples/bench.json，填真实额定值和报价。用 select 追问和排错，用户确认后将副本的 confirmed 改为 true，再运行 `.\skills\rover.cmd build A2 --config skills/rover-select/examples/A2.json`。需保留 revision 字段并改为新版本号。A1 板型从 bench-a1.json 起步。生成结果位于 output/hardware/A2。生成器拒绝覆盖目录。
- build 是参考板型的确定性生成器，platform 选择 A1 或 A0。三种接口共板。配置影响选型、外部驱动说明、成本与固件参数，A1 的料号、封装与网络在 [a1.py](../skills/rover-eda/scripts/a1.py) 定义，A0 在 [boards.py](../skills/rover-eda/scripts/boards.py)。改过 A1 定义后先运行 `route`。换主控、换采样器、改电平或合并已有人工布线仍需针对性改版。check 离线查板级数据与锁定位置，--eda 进行真实编辑器回读，--preview 另写审查文件。
- CAN 和 UART 使用自定义 bench-v1 样例。PWM 属于开环控制，编码器采实际轮速。默认禁止实机输出。按接口文档配置 Wi-Fi 后运行 `.\skills\rover.cmd console --bridge 192.168.1.50`，地址换成 Pico W 实际地址。界面保留模拟与设备标识。

## 录制 45 秒演示

```powershell
.\skills\rover.cmd console --take
```

首次打开本地页面后循环演示直行、左转、右后轮失联、停车负载异常及恢复。录制时保留“离线模拟”标记。字幕生成脚本见 [subtitles.py](../skills/rover-media/scripts/subtitles.py)，在仓库根运行 `.\skills\rover.cmd subtitles` 重建字幕。

![调试台自动演示截图](media/console.png)
