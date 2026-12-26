# Core 通过 J4 维护固件

适用于 **STM32G0B1VET6、J4 接 PD0/PD1、带 JP4 的 Core**。使用芯片原厂系统存储器中的引导程序，不占用户 Flash。先核实实板引脚和选项字节。旧板若将 CAN1 接在 PD12/PD13，原厂引导程序无法从该接口升级。J5 供应用使用，修改应用的 `can.bus` 不会改变原厂升级口。

当前只提供硬件设计、[Python 离线预检](../scripts/can_update.py)和以下台架步骤。尚无经实板验证的烧录主机、主控应用镜像或升级记录。此方案依赖现场切换启动模式和独占维护线，不提供车载远程升级、自动回滚或签名验证。

## 准备工具和镜像

- 准备 ST-LINK 和 STM32CubeProgrammer，经 J17 做 SWD 读取、首次配置和恢复。CAN 端另备主动收发的 **CAN FD + BRS** 适配器和明确支持 ST AN5405 的主机工具。经典 CAN 和只听模式无法完成这项工作。[UM2237 Rev30](https://www.stmcu.jp/wp/wp-content/uploads/2017/12/UM2237_Rev30.pdf) 第 32、111 页的 CAN 参数不能证明 `port=CAN` 或手头的 STLINK-V3SET 支持该 FDCAN 协议。
- 用本次生成的 [rover.h](../../../output/hardware/rover.h)、工程提交与目标板号核对固件。要求常规双 Bank 映射、从 `0x08000000` 开始的平坦二进制、片内向量表、无外部包头。核查链接脚本和映射文件，禁止将 ELF、HEX 改扩展名。下方路径为示例，使用实际的文件名，报告文件须为 `output` 下尚不存在的 JSON。

```powershell
./skills/rover.cmd can-check output/firmware/core.bin --report output/logs/preflight-001.json
```

- 默认按 128 KiB SRAM 检查初始栈。确认实板关闭 SRAM 奇偶校验、链接脚本使用 144 KiB 后方可加 `--sram-kib 144`。检查还覆盖 512 KiB Flash 容量、栈顶 8 字节对齐、Reset、NMI、HardFault 的 Thumb 地址和非空入口。通过只表示格式和部分向量合理，不能证明固件可运行。
- 在内存里模拟已擦除的页面、写入分块和整页对比。每页 2048 字节，每次写入最多 256 字节，不跨页。末帧补 `FF` 至 64 字节，含初始栈和复位入口的首个 64 字节最后写，减少半成品启动的机会。此顺序属于工程建议，不能保证掉电安全。脚本不连接设备，不模拟总线时序、应答、擦写硬件或电源故障。
- 核对报告的 SHA-256 与可信发布记录。检查从 `base` 至 `erase_end_exclusive` 之前的全部页面，包括镜像末尾到页尾。若覆盖校准、参数、保留分区或其他镜像，停止并调整分区与备份。报告中的哈希仅可检验文件一致性。

## 先断动力，再进原厂引导

1. 切断电机动力，断开 J18 常闭回路。拆下 Dock，断开驱动、J5、USB 数据线、外接串口和可能产生跳变的编码器等。原厂引导还检测 USB DFU、USART1/2/3、I²C1/2 和 SPI1/2，其他接口活动可能让芯片进入错误的通道。J18 只作用于 PWM 缓冲器，无法隔离 CAN 或串口指令。
2. 断电连接适配器与 J4，按 **CANH、CANL、GND** 一一对应。只接这一块目标板。两端各 120 Ω，板端需要内置终端时才闭合 JP1。断电测 H 与 L 之间约 60 Ω。J2 使用独立限流稳压 5 V，测 TP1、TP2 和 U7 的 VCC、VIO。不要从 SWD 或适配器重复供电。
3. 首次装配时 JP4 保持断开。经 J17 读取并存档器件标识、硅版本、选项字节、Flash 容量、读写保护、Bank 映射和 SRAM 配置。核实 BOOT0 引脚模式需要 **BOOT_LOCK=0、nBOOT1=1、nBOOT_SEL=0**。AN2606 对选择位写作 nBOOT0_SEL，G0 的 CMSIS 宏为 `FLASH_OPTR_nBOOT_SEL`。若 nBOOT_SEL=1，启动取决于软件选项 nBOOT0，跳线无效。仅在已授权的首次装配流程中按需配置和复核，不要每次升级都重写选项。不要自动更改 RDP、WRP、PCROP、BOOT_LOCK 或 Bank 映射，不依赖空片自动引导。
4. 断电并断开 SWD。PA14 同时是 SWCLK 和 BOOT0，闭合 JP4 经 R36 的 1 kΩ 上拉。按住 SW1 后上电，确认 PA14 为高电平再释放 SW1。升级期间保持 JP4 闭合。测 TP5 应为高，PWM 与方向输出应维持关断，任何异常先断电排查。

## 仅在独立台架执行的主机流程

|项目|原厂维护参数|
|---|---|
|物理接口|FDCAN1，PD0 / U1.78 接 U7 RXD，PD1 / U1.79 接 U7 TXD，AF3，经 J4|
|帧格式|标准 11 位 ID，CAN FD，BRS 开启，正常模式|
|速率|仲裁 250 kbit/s，数据 1 Mbit/s，两段采样点均为 80%|
|原厂时钟|HSI 经 PLL，系统 60 MHz，FDCAN 内核 20 MHz。原厂分频、BS1、BS2、SJW 分别为 1/63/16/16 和 1/15/4/4。适配器按自身时钟配速率|

1. 先只做握手与读取。用标准 ID `0x111`、DLC 1、数据 `0x5A` 同步。协议高于 2.1 要求这一帧，较早版本可接受任意帧。设备响应使用 ID `0x111`。按 AN5405 的状态机依次运行 Get `0x00`、Get Version `0x01` 和 Get ID `0x02`，记录命令集、协议版本、保护状态及原始 ID。协议版本与芯片 ROM 版本分开记录。AN5405 第 4.3 节正文和图示的 ID 字节序有出入，用经验证的工具结合 SWD 所读型号确认。
2. 仅在板号、芯片、写权限、备份和页范围都核准后开始更新。Erase Memory `0x44` 每次只擦所需的一页并检查空白，不用整片或整 Bank 擦除。常规映射的 Bank 2 从 `0x08040000` 开始。AN2606 表 112 记录 G0B1 ROM V9.2 存在 Bank 2 多页擦除问题，跨 Bank 时须在实板复核页编号。
3. Write Memory `0x31` 和 Read Memory `0x11` 使用 4 字节大端地址及 1 字节的长度减一，单次最多 256 字节。按主机流程逐步等待响应，写数据帧为 64 字节，读取时只保留请求的有效长度。协议 ACK `0x79`、NACK `0x1F` 与 CAN 总线的应答位分开判读。写保护可能使擦写无效，即使返回 ACK 也必须回读。
4. 从 `0x08000000` 独立回读全部涉及的页，保存为另一个 BIN 后对比。预检也接受只读到镜像末尾的文件，此时不能证明页尾仍为空白。文件来源须由操作者记录。记录首个差异地址，任何差异都禁止正常启动。

```powershell
./skills/rover.cmd can-check output/firmware/core.bin --readback output/logs/readback-001.bin --report output/logs/verify-001.json
```

5. 只有实际回读一致才断电、断开 JP4，再重新上电。ROM V9.2 的 Go 可能清除 DBG_SWEN，优先硬件复位和冷启动。保持动力断开，核对应用版本、SWD 可连接性、TP5、各输出和两路 CAN，再按[联调计划](g0b1.md)验证。恢复接线后不得自动使能电机。
6. 超时、NACK、掉电或回读失败时保持动力隔离，重新核对接线、终端、速率和启动条件，重新识别器件并从逐页擦写开始恢复。无响应时注意空片复位标记异常，尝试完全掉电后重启。需 SWD 救援时断电并先断开 JP4，再经 J17 连接和复查，不自动解除保护。

## 改板回归和证据

- 复核 [boards.py](../../rover-eda/scripts/boards.py) 和实板波形。ROM 把 PB10/PB11 配为 I²C2，PWM 使能请求和反馈应使用 PE12 和 PE14。保持 R19 上拉和 J18 断开，检查从上电、复位到进入 ROM 的整个过程中，TP5 无低脉冲。ROM 会配置 PA6/PB14 为 SPI 输出，须在缓冲器之后复测四路 PWM 和方向。IMU_CS 由 R38 上拉，避免 ROM 扫描 USART3 时误选 IMU。
- 检查 PB13 在 ROM 中作 SPI2 时钟输入的弱下拉不会令 U8 TXD 变低。以 3.3 V、R37 的 4.7 kΩ 上拉加 5% 公差、25 kΩ 下拉及合计 15.1 µA 漏电估算，电平约 2.69 V，高于 `0.7 × VIO = 2.31 V`。这是静态估算，应实测复位期间 U8 TXD 和总线空闲电平。PD0/PD1 还涉及 UCPD2，检查上电 RXD、TXD 及显性脉冲，应用按 DS13560 表 12 注 3 处理 UCPD2_STROBE。应用初始化不能更改原厂 ROM 引导时行为。
- 留存 Git 提交、板号、芯片版本、选项字节、主机和适配器版本、终端电阻、供电、波形、握手与操作日志、覆盖地址、镜像哈希、回读长度与对比结果、断电恢复过程和冷启动版本。离线检查、实板维护和装车结果分栏记录。

## 核对资料

- ST [AN2606 Rev70](https://www.stmcu.jp/wp/wp-content/uploads/2017/08/AN2606_Rev70.pdf) 表 2 的 Pattern 11、第 50 节表 111、图 66 和表 112。ST [AN5405 Rev8](https://www.stmcu.jp/wp/wp-content/uploads/2019/12/AN5405_Rev8.pdf) 第 2 至 4 节。
- ST [DS13560 Rev3](https://datasheet.lcsc.com/datasheet/pdf/3d64feb4cdc2a68a0c23eb6ae93b103c.pdf?productCode=C2829192) 第 3.4 节、表 12 和表 55。NXP [TJA1051 Rev9](https://www.nxp.com/docs/en/data-sheet/TJA1051.pdf) 表 7。
- ST [G0B1 启动文件](https://github.com/STMicroelectronics/cmsis-device-g0/blob/7c77b7cbcee497dfbb5cc08f9562a80515e78013/Source/Templates/gcc/startup_stm32g0b1xx.s)、[器件头文件](https://github.com/STMicroelectronics/cmsis-device-g0/blob/7c77b7cbcee497dfbb5cc08f9562a80515e78013/Include/stm32g0b1xx.h)和 [Flash HAL](https://github.com/STMicroelectronics/stm32g0xx-hal-driver/blob/289ef6c8ff0922878e99d253f29be76851f8f28e/Inc/stm32g0xx_hal_flash.h)。更换 MCU、Flash 容量或封装后重新核对。
