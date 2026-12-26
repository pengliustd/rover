---
name: rover-project
description: 在 Rover 项目每轮对话中读取和维护用户要求、设计更正、决策及证据。用于接续需求、整理技能、仅用 skills 迁移或恢复双板工程、复核项目约定。
---

## 先读用户已确认的要求

开始本项目的任务时读 [对话记录](references/对话记录.md) 的现行要求和与任务有关的条目。功能范围以 [任务书](references/四轮差速智能移动底盘-项目目标简述.txt) 和后续用户明确指示为准。不要再次询问已经给出的条件。用户的新要求替代有冲突的旧要求，其余继续有效。

## 每轮如何更新

1. 把本轮影响后续工作的用户需求、偏好、纠正、器件实情、工程经验或实测结论归纳到对话记录。用顺序编号、日期、用户原意、适用范围、落实位置和验证状态。涉及取舍时保留用户给出的理由。没有新增事实的重复确认或进度询问无需重复抄写。
2. 用户已确认、用户提供但待验证、开发时假设、软件检查和硬件实测分开记录。提问不能自动当作选型确认，模拟曲线不能作为实测。更正时更新现行要求，旧条目标注由哪一轮替代。
3. 同步修改对应领域的 SKILL.md、规则脚本、案例或测试。定位具体文件，避免只写一段历史摘要。新增内容可复用时写到 skills，本次工程与交付物写到 output。结束前检查新旧入口、命令与记录是否一致。
4. 只保留本项目需要的对话要点。仓库可能公开，不写账号口令、令牌、Wi-Fi 密钥、个人绝对路径或无关聊天。仅在宿主能读写项目时维护记录，不依赖后台监听。

## 跨板决策

板间一律用 [JST-XH 五针线束](../rover-eda/references/JST线束.md)。调试底板集成 Wi-Fi，选型查[候选清单](../rover-select/references/wifi.md)。核对多个核心板的[桥接与供电](../rover-bench/references/多板串口.md)，预留 Core J4 [原厂 CAN FD 烧录](../rover-bench/references/CAN升级.md)。项目不附真实 Wi-Fi 密钥和实机固件。

## 项目入口

只保留 `output/hardware/Core` 与 `output/hardware/Dock` 这一套工程，用 Git 查历史。两板都要四层。主控系列已确定为 STM32G0B1，当前工程选用 VET6。Windows 使用[项目内 Python](../runtime/README.md)。硬件变更后要验证客户端中的器件 3D、层叠、网表和 DRC。

要能只靠 skills 从头恢复。生成输入、脚本和文档模板要随输出同步，保留用户手改和实测记录。按[迁移指南](references/迁移.md)运行 `portable` 在临时目录复建，必要时加 `--reroute`。只有缺少硬件工程时才用 `restore`。禁止靠删除用户工程做恢复测试。

- [选型](../rover-select/SKILL.md) 管理参数、计算、选型依据与案例。
- [电路](../rover-eda/SKILL.md) 管理两板生成、复用、接口和防错检查。
- [嘉立创命令行](../easyeda-cli/SKILL.md)、[中文格式规范](../easyeda-format/SKILL.md)及[工程操作工具](../easyeda-eprj3/SKILL.md)按[固定上游版本](references/嘉立创技能来源.md)保留。扩展经验写到 rover-eda。
- [联调](../rover-bench/SKILL.md) 管理固件、调试台与七个验证场景。
- [宣传视频](../rover-media/SKILL.md) 管理演示步骤、素材与字幕生成。
- 跨领域改动后在根目录执行 `./skills/rover.cmd test` 或 `python3 -B skills/rover.py test`。涉及 EDA 时再执行 `check --eda`，完成后确认本次创建的会话关闭。
