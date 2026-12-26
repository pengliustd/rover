# 快速定位

- CLI 以 4.1.128.eafc08c8 为基准。可用 ROVER_EDA 指定可执行文件全路径。PowerShell 获取帮助输出用 `lceda-pro --help | Out-String`。升级后重查 `doc format --class-name TPadNetWire` 和 `doc api --class-name PCB_Drc --method-name checkDetailed`。
- 原理图单位 0.01 英寸，页面内部 Y 向下。PCB 用 mil，顶视 Y 向上。落盘用 LF 和 UTF-8，DOCHEAD 分文档，组件属性按键编码。PAD_NET 的 ID 含部件 ID、焊盘编号和封装内局部 ID，任意一项错都可能造成飞线。
- 文件校验可能提示跨文档 REF_UNVERIFIABLE。只有实际打开工程之后再取原理图与 PCB 网表，才能核实外部引用。4.1.128 回读用 components 下的 pinInfoMap。通道来自原理图元件顺序，详见 E01。不要跳过编辑器的 Import Changes 差异。
- 项目就绪与图页就绪是两次等待。回读脚本在启动阶段短暂重试，然后逐页等待标签加载。检查失败保留原件，检查结果不完整不能归为通过。
- A0 用 0.125 mm 网格、0.18 mm 走线和 0.6/0.3 mm 过孔。优先引出 IMU 和若干长线是本版布局的经验。遇到无法连接先看局部出口、器件位置及避让，再改布线顺序。不要降低制造间距来消除提示。自动布线没有优化差分阻抗、电源压降或返回路径。
- 查采集路径时从 J3 的 S+、S− 追到 R1、R2 和 U2.10、U2.9，U2.8 直取 S+。从 U2.4/5 与 U3.14/13 追到 Pico 24/25。总功率与相电流不可互换。

## A1 与离线检查

- 没有客户端时，可用官方 [easyeda-format-skill](https://github.com/easyeda/easyeda-format-skill) 的 validate-source.js 校验 .esch2、.epcb2、.ecfg，只需 Node。[easyeda-eprj3-skill](https://github.com/easyeda/easyeda-eprj3-skill) 另有 validate、drc、netlist、padcheck。drc 默认门槛是 10 mil 间距和 8 mil 线宽，按工艺值核对时加 `--clearance 5.98 --min-track 7.8 --edge 11.8`。
- 已核实源码的误报有两类。drc 只把同一层的铺铜算进连通，内层 3V3、5V 会报未连通。padcheck 计算焊盘轮廓时忽略 padAngle，USB-C 外壳脚会报间隙为 0。遇到新的报错仍要逐类查因，不能直接归为误报。
- 铺铜只写边界，客户端打开时重算填充。脚本里先调用 rebuildAllCopperRegions 再跑 DRC，否则内层电源还是开路。
- 封装外形用折线写，不用 R 矩形，部分工具对 R 的纵向理解不一致。槽孔的 width 是槽长，竖槽用 padAngle 90 表达。
- LAYER_PHYS 的厚度按官方模板的实际数值写成 mil，与格式文档所说的单位不一致，首次打开时核对叠层。
- 客户端打开工程后会给 .eprj3 补 default_sheet 和 owner，索引因此与重建结果不同，不代表设计被改。
- Cowork 的命令行是隔离的 Linux，调不到 Windows 客户端。由用户在 Windows 上运行 probe 或 check，结果写进 output 后再回读。
