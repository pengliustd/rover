# Rover · 四轮差速智能移动底盘

|目录|用途|
|---|---|
|[skills](skills/rover-project/SKILL.md)|[对话记录](skills/rover-project/references/对话记录.md)、[任务书](skills/rover-project/references/四轮差速智能移动底盘-项目目标简述.txt)、[选型](skills/rover-select/SKILL.md)、[电路](skills/rover-eda/SKILL.md)、[联调](skills/rover-bench/SKILL.md)和[宣传视频](skills/rover-media/SKILL.md)|
|[output](output/README.md)|[双板工程](output/hardware/A1/)、[接口文档](output/docs/接口-A1.md)、[复现记录](output/docs/验证.md)和[宣传素材](output/media/分镜.md)|

在项目根运行 `./skills/rover.cmd test` 自检，运行 `./skills/rover.cmd console` 打开调试服务。其他平台将入口替换为 `python3 -B skills/rover.py`。更多命令见[使用说明](output/README.md)。

当前版本为 [A1](output/hardware/A1/)，核心板主控 STM32H723VGT6，带三路 CAN FD。A1 与 A0 都未打样。A1 还没有经过嘉立创客户端 DRC，固件也未移植。
