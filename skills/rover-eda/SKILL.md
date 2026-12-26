---
name: rover-eda
description: 生成、改版和检查 Rover 两板的嘉立创 EDA 工程。覆盖 STM32H723 三路 CAN FD 核心板 A1、Pico W 调试底板、四层叠层、布局布线、铺铜、BOM、引脚头文件、离线检查与客户端 DRC，也能复现 A0。
---

在项目根运行以下命令，Windows 可将 `python3 -B skills/rover.py` 换为 `./skills/rover.cmd`。当前版本是 A1。配置里的 platform 决定板型，`h723-a1` 对应 A1，缺省或 `pico-a0` 对应 A0。

1. 先读[布局布线经验](references/layout.md)。涉及主控、CAN 或引脚时再读 [STM32H723 要点](references/stm32h723.md)。
2. 改版前用 `check 旧目录` 记录基线。A1 的器件、网络、位置、手工铜、禁布和丝印都在 [a1.py](scripts/a1.py)，A0 在 [boards.py](scripts/boards.py)。J1、四个 M3 孔和两板外形锁定。J3 只作检测，承载电流的是外置四端分流器。确认不接的引脚网络留空，生成时会写 NO_CONNECT，不要借此掩盖漏接。
3. 改过 a1.py 就运行 `route`。它重新布线，由独立检查器核对，通过才保存到 [layouts/a1.json](layouts/a1.json)。布局指纹对不上时 `build` 会拒绝生成。
4. 对用户确认的配置运行 `build A2 --config skills/rover-select/examples/A2.json`，写入新目录 output/hardware/A2。只复现未确认样例时用 `build replay --config skills/rover-select/examples/bench-a1.json --demo`。已有目录不会被覆盖，编辑器里的人工修改也不会被合并，需要保留时另存版本。
5. 运行 `check 目录`。A1 只读生成的文件，逐脚比对原理图、PCB 与定义，重算间距、孔距、连通、内层铜面和器件重叠。
6. 需要客户端时先运行 `probe`。它用 [easyeda-cli](../easyeda-cli/SKILL.md) 的检测器定位客户端，把本机版本的格式定义存到 output/.work/eda.json。同时装有国内版和国际版时用 ROVER_EDA 指定。再运行 `check 目录 --eda`，它在临时副本里校验格式、打开工程、重建铺铜、回读网表并跑两类 DRC，最后关闭自己创建的会话。不要操作用户已开的会话。离线检查通过不能代替这一步。
7. 需要制造文件时运行 `check 目录 --preview`，核对 REVIEW_ONLY 里的层、钻孔与贴装坐标，并更新 revision.md 的改动原因和实测情况。DRC 通过后仍要人工复核电流、回流、晶振、采样噪声、防护和装配，保留签核，避免误下单。

[故障定位](references/debug.md)覆盖格式、布线、回读和离线工具误报。
