# Rover 项目技能入口

每轮先读 [rover-project](skills/rover-project/SKILL.md) 和[用户要求与对话记录](skills/rover-project/references/对话记录.md)。把新需求、纠正、用户决策及实测经验及时整理到记录和相关领域技能，保留适用条件与来源。区分开发假设和用户确认。

- 载荷、轮速、供电、采购和部件复用见 [rover-select](skills/rover-select/SKILL.md)。
- 两板生成、修改、接口锁定、网表回读和规则检查见 [rover-eda](skills/rover-eda/SKILL.md)。
- 调用本机嘉立创 EDA 客户端的命令行见 [easyeda-cli](skills/easyeda-cli/SKILL.md)。这是官方 Skill，原样保留，项目自己的经验写到 rover-eda。
- 控制、日志、复现和台架验证见 [rover-bench](skills/rover-bench/SKILL.md)。
- 录屏、口播、分镜和字幕见 [rover-media](skills/rover-media/SKILL.md)。

[任务书](skills/rover-project/references/四轮差速智能移动底盘-项目目标简述.txt)与所有复用逻辑放 skills，交付物和生成文件放 output。只维护 output/hardware 下的一套 Core 和 Dock，历史由 Git 管理。两板均做四层，主控 STM32H723VGT6 与样例参数待用户确认。使用项目内 Python 和嘉立创专业版复核网表、层叠、DRC、飞线与器件 3D。将仿真、编辑器检查、台架实测与正式装车分开报告。
