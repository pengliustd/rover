---
name: rover-eda
description: 从确认的 Rover A0 方案生成嘉立创 EDA 双板原理图、PCB、布线、BOM 和固件配置，核对锁定孔位、接口、采集路径及编辑器回读网表，检查 DRC 或导出审查版制造文件。
---

在项目根运行以下命令，Windows 可将 `python3 -B skills/rover.py` 换为 `./skills/rover.cmd`。

1. 对确认的配置执行 `python3 -B skills/rover.py build A1 --config skills/rover-select/examples/A1.json`，写入新的 output/hardware/A1。仅复现未确认样例时使用 `build replay --demo`。确认实际承载电流的是外置四端分流器，J3 仅作检测。
2. 板级定义在 [boards.py](scripts/boards.py)。先从 Core 核对 M3 安装孔、J1 坐标、间距和引脚序，Dock 同向叠放。用 `check 旧目录` 先记录基线。改动期间保留人工布线与机械锁定的旧版，脚本按模板新建，不能合并任意人工修改。
3. 调整封装时同时检查焊盘序、封装手册、板外接线、失效电平和装配空间。修改网名后核对原理图线端、PCB 的 PAD_NET、同名节点、固件 GPIO。留空仅用于确认不接的脚，模板为其生成 NO_CONNECT。检查实际未接清单，避免掩盖漏接。
4. 执行 `check 新目录 --eda`。它在临时副本里用 CLI format validate、open、invoke 和 session close，核对每个器件的位号、值、封装和每针网络，分别报告两类 DRC。命令差异先查安装版 --help 和 doc。不要操作用户已开的会话。仅离线 check 无法证明编辑器能正确读图。
5. 需审查制造文件时运行 `check 新目录 --preview`。核对 REVIEW_ONLY 里的层、钻孔与贴装坐标，更新 revision.md 的改动原因和实测情况。DRC 通过也需复核电流、地回路、晶振、测量噪声、天线禁布、连接器防反和端接。留出人工签核，避免误下单。

[故障定位](references/debug.md) 覆盖本项目实遇的格式、自动布线及回读问题。
