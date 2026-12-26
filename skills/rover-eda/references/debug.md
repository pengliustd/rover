# 快速定位

- CLI 以 4.1.128.eafc08c8 为基准。可用 ROVER_EDA 指定可执行文件全路径。PowerShell 获取帮助输出用 `lceda-pro --help | Out-String`。升级后重查 `doc format --class-name TPadNetWire` 和 `doc api --class-name PCB_Drc --method-name checkDetailed`。
- 原理图单位 0.01 英寸，页面内部 Y 向下。PCB 用 mil，顶视 Y 向上。落盘用 LF 和 UTF-8，DOCHEAD 分文档，组件属性按键编码。PAD_NET 的 ID 含部件 ID、焊盘编号和封装内局部 ID，任意一项错都可能造成飞线。
- 文件校验可能提示跨文档 REF_UNVERIFIABLE。只有实际打开工程之后再取原理图与 PCB 网表，才能核实外部引用。4.1.128 回读用 components 下的 pinInfoMap。通道来自原理图元件顺序，详见 E01。不要跳过编辑器的 Import Changes 差异。
- 项目就绪与图页就绪是两次等待。回读脚本在启动阶段短暂重试，然后逐页等待标签加载。检查失败保留原件，检查结果不完整不能归为通过。
- A0 用 0.125 mm 网格、0.18 mm 走线和 0.6/0.3 mm 过孔。优先引出 IMU 和若干长线是本版布局的经验。遇到无法连接先看局部出口、器件位置及避让，再改布线顺序。不要降低制造间距来消除提示。自动布线没有优化差分阻抗、电源压降或返回路径。
- 查采集路径时从 J3 的 S+、S− 追到 R1、R2 和 U2.10、U2.9，U2.8 直取 S+。从 U2.4/5 与 U3.14/13 追到 Pico 24/25。总功率与相电流不可互换。
