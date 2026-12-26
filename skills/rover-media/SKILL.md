---
name: rover-media
description: 制作 Rover 宣传视频分镜、旁白和字幕，运行 45 秒离线录屏演示，按对话中更新的演示目标同步调整画面、时间码和证据标记。
---

1. 读 [分镜源模板](references/分镜.md)，选择 15 秒短片、45 秒故障演示或 90 秒技术介绍。用户后续指定的受众、卖点、时长与禁用表述记入[对话记录](../rover-project/references/对话记录.md)。仅迁移 skills 时，执行 `./skills/rover.cmd subtitles` 即可恢复分镜、[离线演示截图](references/console.png)和三条字幕，无需先建 PCB。
2. 演示从根目录执行 `./skills/rover.cmd console --take`。先开录屏，再打开本地调试台。场景时间在 [take45](../rover-bench/scripts/console.py) 定义，自动演示禁接实机。保留离线标识，实物现场镜头与模拟数据分开标注。
3. 修改 [交付分镜](../../output/media/分镜.md) 后运行 `./skills/rover.cmd subtitles` 或 `python3 -B skills/rover.py subtitles`。[字幕脚本](scripts/subtitles.py)优先读取现有分镜，按表格最后一列重写 UTF-8 SRT，核对从零起连续、无重叠、总时长与标题一致。工程 `restore` 只补缺失文件。要带走新脚本，先把认可的改动同步回 references 中的源模板。修改调试台后在自动演示约第 30 秒重新截取 1360×1050 画面，核对“离线模拟”、IDLE_POWER 与约 31.2 W，再同步截图。输出统一放 output/media。
4. 价格按 [bench.json](../rover-select/examples/bench.json) 当次计算值标明“示例估价”。拍摄时只用 [Core](../../output/hardware/Core) 和 [Dock](../../output/hardware/Dock)，按[接口](../../output/docs/接口.md)核对位号。四层板可展示铜层与 3D 预览，区分简化模型与实际器件。只引用本次 Python、嘉立创 EDA 的真实报告，保留“尚未打样”标记。录屏隐藏凭据和无关窗口。
5. 拍[无线方案](../rover-select/references/wifi.md)时先标板名。Dock 的 Pico W 集成 Wi-Fi，J5 外接 5 V，J1–J4 各以 JST-XH 5P 直通线接一块 Core J1，禁用杜邦直插示意。四路各 115200，前两路硬件 UART，后两路依赖 PIO、DMA 与运行时。最多四口同时监看，运动控制独占。四口并发和 Core J4 的 FDCAN1 原生引导升级均标“待实测”，不能混淆两板 J4。
