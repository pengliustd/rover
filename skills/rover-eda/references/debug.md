# 快速定位

- CLI 以 4.1.140.8cc86230 为基准。可用 ROVER_EDA 指定可执行文件全路径。PowerShell 获取帮助输出用 `lceda-pro --help | Out-String`。升级后重查 `doc format --class-name TPadNetWire` 和 `doc api --class-name PCB_Drc --method-name checkDetailed`。
- 原理图单位 0.01 英寸，页面内部 Y 向下。PCB 用 mil，顶视 Y 向上。落盘用 LF 和 UTF-8，DOCHEAD 分文档，组件属性按键编码。PAD_NET 的 ID 含部件 ID、焊盘编号和封装内局部 ID，任意一项错都可能造成飞线。
- 文件校验可能提示跨文档 REF_UNVERIFIABLE。只有实际打开工程之后再取原理图与 PCB 网表，才能核实外部引用。4.1.140 回读用 components 下的 pinInfoMap。通道来自原理图元件顺序，详见 E01。不要跳过编辑器的 Import Changes 差异。
- 项目就绪与图页就绪是两次等待。回读脚本在启动阶段短暂重试，然后逐页等待标签加载。检查失败保留原件，检查结果不完整不能归为通过。
- 4.1.140 桌面保存后，工程索引可能补版本与时间戳，原理图和符号可能重排并写入 `yAxisDirection=up`。R010 复建时已核对，按文档 UUID、图元 ID、最新 ticket 和坐标方向归一后，Core 全部记录一致。[readback.py](../scripts/readback.py) 对显式标明向上的本项目原理图和符号翻转 Y 坐标，含多边形顶点，不改 PCB 和源文件。若仍有差异，先保护现场手改再排查。
- J3 的 S+、S− 分别通过 R10、R11 到 U6 的 IN+、IN−，R12 分支接 VBUS_F。U6 是 INA226。总功率与相电流不可互换。
- 电气定义保存在 [boards.py](../scripts/boards.py)。空网只允许有意不接的引脚。芯片属性警告需按位号、制造商型号和供应商料号回查，不能靠删除料号消警。

## 原生校验与离线工具

- 本地 [easyeda-format](../../easyeda-format/SKILL.md) 的 validate-source.js 校验 .esch2、.epcb2、.ecfg。[easyeda-eprj3](../../easyeda-eprj3/SKILL.md) 另有 validate、drc、netlist、padcheck。按[离线检查](离线检查.md)用 Node.js 交叉核对。drc 默认门槛是 10 mil 间距和 8 mil 线宽，按工艺值核对时加 `--clearance 5.98 --min-track 7.8 --edge 11.8`。
- 已核实源码的误报有两类。drc 只把同一层的铺铜算进连通，内层 3V3、5V 会报未连通。padcheck 计算焊盘轮廓时忽略 padAngle，USB-C 外壳脚会报间隙为 0。遇到新的报错仍要逐类查因，不能直接归为误报。
- 先激活标签，再等待文档就绪。重建铺铜后核对飞线和 DRC，不以网表相同推断铜已连通。原理图引脚热点按 10 格对齐。若出现 NETOBJECTONGRID，从器件原点和引脚偏移两处检查。
- 原生 getStackup 返回 mil。层号 1、15、16、2 是从顶到底四层，含阻焊模板总厚 63.235 mil。检查实际导出的 GTL、G1、G2、GBL。孔径槽长看 width，竖槽使用 padAngle 90。
- `check --preview --fill` 先在副本中保存，仅按区域 ID 将 POURED 回填，避免拷回编辑器改过的 owner、工程索引或其他图元。保存结果最后一行有时没有分隔符。重新读取时应兼容两种结尾。
- 4.1.140 的 invoke 返回上限为 8 MiB。二进制数据按 3 字节整倍数分片编码为 Base64。STEP 可达数十 MB，在客户端取位号集合即可，不要带回整份装配做日常检查。
- 本次 Core 在副本保存后遇到 420 秒 invoke 超时，未取得可用结果。已在 [readback.js](../scripts/readback.js) 对 Gerber、坐标、STEP、3D 标签和截图分别限时，销毁临时会话后重新检查成功。首次超时的具体原因未查明。仅见到副本文件更新不能代表导出成功。恢复后请核对 `step_parts`、位号、原生截图和所有铜层。

## 预览只有裸板

1. 确认打开的是工作区 [Core](../../../output/hardware/Core/Core.eprj3) 或 [Dock](../../../output/hardware/Dock/Dock.eprj3)。旧窗口不会跟随本地文件路径变更。重新进入 PCB 的 3D 预览。
2. [models.json](models.json) 中的 lookup 代表从嘉立创系统库检索封装的来源，只有 devices 里的料号进入已填料号的 BOM。设备元数据需要 3D Model、标题、变换和高度。只写高度可能得到方块。不同机器无法共享绝对路径的本地库标识。
3. 先核对 getState_Model3D，再关闭自动补体导出 STEP，将各装配实例与拟装清单比对，最后看原生截图。USB 朝向、引脚方向、插座偏移、两侧高度等不能从位号数量推断。预览标签就绪时模型资源可能仍在加载。
4. 离线使用 [3D.html](../../../output/hardware/3D.html)，或用 [step_models.py](../scripts/step_models.py) 生成的各封装 STEP 做空间初查。它们是按焊盘构建的示意模型，机械定稿须换用经核实的器件图。
