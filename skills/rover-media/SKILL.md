---
name: rover-media
description: 制作 Rover 宣传视频分镜、旁白和字幕，运行 45 秒离线录屏演示，按对话中更新的演示目标同步调整画面、时间码和证据标记。
---

1. 读 [分镜与口播](../../output/media/分镜.md)，选择 15 秒短片、45 秒故障演示或 90 秒技术介绍。用户后续指定的受众、卖点、时长与禁用表述记入[对话记录](../rover-project/references/对话记录.md)。
2. 演示从根目录执行 `./skills/rover.cmd console --take`。先开录屏，再打开本地调试台。场景时间在 [take45](../rover-bench/scripts/console.py) 定义，自动演示禁接实机。保留离线标识，实物现场镜头与模拟数据分开标注。
3. 修改分镜表后运行 `./skills/rover.cmd subtitles` 或 `python3 -B skills/rover.py subtitles`。[字幕脚本](scripts/subtitles.py)按表格最后一列写出 UTF-8 SRT，核对从零起连续、无重叠、总时长与标题一致。视频输出统一放 output/media。
4. 价格、板卡型号和通过的测试以本版工程的输出为准。保留“示例估价”“尚未打样”等证据边界，录屏隐藏凭据和无关窗口。
