# Rover 项目技能入口

每轮先读 [rover-project](skills/rover-project/SKILL.md) 和[用户要求与对话记录](skills/rover-project/references/对话记录.md)。把新需求、纠正、用户决策及实测经验及时整理到记录和相关领域技能，保留适用条件与来源。区分开发假设和用户确认。

- 载荷、轮速、供电、采购和部件复用见 [rover-select](skills/rover-select/SKILL.md)。
- 两板生成、修改、接口锁定、网表回读和规则检查见 [rover-eda](skills/rover-eda/SKILL.md)。
- 仅用 skills 重建或迁移见[迁移指南](skills/rover-project/references/迁移.md)。已有工程用 `portable` 试复建，空目录运行 `restore`。
- 调用嘉立创客户端见 [easyeda-cli](skills/easyeda-cli/SKILL.md)，读写格式见 [easyeda-format](skills/easyeda-format/SKILL.md)，文件夹工程和离线工具见 [easyeda-eprj3](skills/easyeda-eprj3/SKILL.md)。按[来源记录](skills/rover-project/references/嘉立创技能来源.md)维护原包，项目经验写到 rover-eda。
- [JST 多板接口与预算](skills/rover-eda/references/JST线束.md)、[Wi-Fi 选型](skills/rover-select/references/wifi.md)和 [Core J4 原厂 CAN 升级](skills/rover-bench/references/CAN升级.md)为通用底板设计依据，保持接口和固件映射一致。
- 控制、日志、复现和台架验证见 [rover-bench](skills/rover-bench/SKILL.md)。
- 录屏、口播、分镜和字幕见 [rover-media](skills/rover-media/SKILL.md)。

[任务书](skills/rover-project/references/四轮差速智能移动底盘-项目目标简述.txt)与所有复用逻辑放 skills，交付物和生成文件放 output。只维护 output/hardware 下的一套 Core 和 Dock，历史由 Git 管理。两板均做四层。核心板按用户要求使用 STM32G0B1，当前采用 VET6 封装型号和两路 FDCAN，具体订货后缀及样例参数为工程选择。硬件修改要同步到 skills，并用项目内 Python 和嘉立创专业版复核网表、层叠、DRC、飞线与器件 3D。将仿真、编辑器检查、台架实测与正式装车分开报告。
