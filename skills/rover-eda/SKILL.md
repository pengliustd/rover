---
name: rover-eda
description: 设计和复查 Rover 的四层 STM32H723 核心板及 Pico W 调试底板，涵盖叠层、布线、网表、3D 模型、原理图、BOM、Python 校验、嘉立创 DRC、飞线与制造数据检查。
---

## 单套工程

当前工程在 [output/hardware](../../output/hardware)。历史由 Git 管理，禁止再分版次目录。入口为仓库根的 `.\skills\rover.cmd` 或 `python3 -B skills/rover.py`。操作嘉立创前读[官方 CLI 技能](../easyeda-cli/SKILL.md)，先运行 `probe`，按本机版本核对 CLI、格式和接口。仅在自己创建的副本上调用原生方法，结束时销毁会话。不要关闭或保存用户打开的窗口。

1. 读[布局经验](references/layout.md)、[故障定位](references/debug.md)。涉及主控或 CAN 时读 [STM32H723](references/stm32h723.md)。改前检查 Git 及当前工程，有手改时先比对。
2. [boards.py](scripts/boards.py) 定义两板的器件、网络、机械锁定、铜区和禁布区。两板始终四层，顺序为 1、15、16、2。J1、安装孔与板框锁定。空网只代表有意不接的引脚。
3. 电气或布局有变化时运行 `route`，通过独立检查后保存到 [copper.json](layouts/copper.json)。新封装同步补充 [系统库关联](references/models.json) 及 [STEP 近似体](scripts/step_models.py)。库检索号仅用于追溯 3D 模型，不能当成器件下单号。
4. 可先用 `build trial --demo` 在忽略目录试生成，`check trial` 复核。替换当前样例用 `build --demo --replace`，正式配置用 `build --config 路径 --replace`。生成器不合并手工编辑。
5. 运行 `check` 逐脚对比并审查几何、四层叠层、铜区、BOM 和模型。运行 `check --eda` 复核真实网表、飞线和两类 DRC。发布审查资料时运行 `check --preview --fill`，再运行 `test`。只有显式加 `--fill` 才允许回写客户端重铺铜缓存。
6. 打开两张客户端截图看方向和落脚。另看 [离线装配](../../output/hardware/3D.html)。检查 [验证记录](../../output/docs/验证.md)，分开列出错误、警告、估算、未做的实测与装车项目。
