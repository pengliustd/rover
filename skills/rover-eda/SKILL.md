---
name: rover-eda
description: 设计、重建和复查 Rover 的四层 STM32G0B1 核心板及 Pico W 调试底板。用于引脚分配、双路 FDCAN、布局布线、网表、3D 模型、BOM、Python 校验、嘉立创 DRC、飞线与制造数据检查。
---

## 单套工程

当前工程在 [output/hardware](../../output/hardware)。历史由 Git 管理，禁止再分版次目录。入口为仓库根的 `.\skills\rover.cmd` 或 `python3 -B skills/rover.py`。操作嘉立创前读[官方 CLI 技能](../easyeda-cli/SKILL.md)，先运行 `probe`，按本机版本核对 CLI、格式和接口。仅在自己创建的副本上调用原生方法，结束时销毁会话。不要关闭或保存用户打开的窗口。

1. 读[布局经验](references/layout.md)、[故障定位](references/debug.md)。涉及主控或 CAN 时读 [STM32G0B1 引脚、时钟与供电](references/stm32g0b1.md)。改前检查 Git 及当前工程，有手改时先比对。
2. [boards.py](scripts/boards.py) 定义两板的器件、网络、机械锁定、铜区和禁布区。两板始终四层，顺序为 1、15、16、2。Core J1 与 Dock J1–J4 改用 JST-XH 5P 直通线束，锁定新接口、原安装孔和板框。空网只代表有意不接的引脚。
3. 电气或布局有变化时运行 `route`，通过独立检查后保存到 [copper.json](layouts/copper.json)。新封装同步补充 [系统库关联](references/models.json) 及 [STEP 近似体](scripts/step_models.py)。库检索号仅用于追溯 3D 模型，不能当成器件下单号。
4. 可先用 `build trial --demo` 在忽略目录试生成，`check trial` 复核。替换当前样例用 `build --demo --replace`，正式配置用 `build --config 路径 --replace`。生成器不合并手工编辑。
5. 运行 `check` 逐脚对比并审查几何、四层叠层、铜区、BOM 和模型。运行 `check --eda` 复核真实网表、飞线和两类 DRC。发布审查资料时运行 `check --preview --fill`，再运行 `test`。只有显式加 `--fill` 才允许回写客户端重铺铜缓存。
6. 打开两张客户端截图看方向和落脚。另看 [离线装配](../../output/hardware/3D.html)。检查 [验证记录](../../output/docs/验证.md)，分开列出错误、警告、估算、未做的实测与装车项目。

## 板间互连与升级

- 设计通用底板或派生核心板，先读 [JST 线束与供电](references/JST线束.md)。运行 `link` 核对电气方向与预算，按物理脚号比较两端和转接网络，执行[互连回归](../rover-project/tests/test_interconnect.py)。变更同时更新[四口桥接](../rover-bench/references/多板串口.md)和[Wi-Fi 选型](../rover-select/references/wifi.md)。
- CAN 烧录必须参考具体型号的 ROM 引导映射。Core J4 为原厂 FDCAN1，PD0/PD1，JP4 为 BOOT0。不得把其他可用 AF 引脚等同于 ROM 固定引脚。按 [CAN 维护流程](../rover-bench/references/CAN升级.md)操作，烧录前断开电机和板间线。

## 快速复建与移植

- **只有 skills** 时在父目录运行 `.\skills\rover.cmd restore`。要同时导出嘉立创审查资料，加 `--preview --fill`。已有目录时用 `portable` 验证副本。具体见[迁移指南](../rover-project/references/迁移.md)。
- **换主控** 时先用 [g0.py](scripts/g0.py) 的方法对照 ST 封装 XML、复用表和 CMSIS，逐脚重查供电、复位、调试口和时钟。同步更新 [C 头文件生成器](scripts/header.py)、[符号分组与引脚表](scripts/project.py)、选型配置和[单元测试](../rover-project/tests/test_g0.py)。相同封装不能证明脚位相同。
- **改接口** 时从插座反查保护、终端、收发器、逻辑电平、控制器引脚和复用号。四轮共用 CAN 时复核节点地址、FIFO 深度及反馈调度。保留 [J1、终端、供电选择和机械检查](../rover-project/tests/test_rover.py)。更新[接口模板](../rover-project/templates/docs/接口.md)和当前输出。
- **改布局** 时先复核手工铜。运行 [route](scripts/solve.py) 会在搜索前查异网短接、铜间距、孔间距和禁布区。布通后独立查开路、悬铜、内层孤岛。只有通过检查的铜才能写入缓存。
- **改文件格式** 时查本地 [中文格式规范](../easyeda-format/SKILL.md) 和 [工程读写技能](../easyeda-eprj3/SKILL.md)。执行[离线交叉检查](references/离线检查.md)，与原生网表和实际铜连通分别核对。升级前阅读[来源和版本](../rover-project/references/嘉立创技能来源.md)。
