# STM32G0B1 核心板复核

用户指定 G0B1 系列。工程选用 STM32G0B1VET6，LQFP100，512 KB Flash，订货号候选 [C2829192](https://www.lcsc.com/product-detail/C2829192.html)。旧主控即便封装外形相同也不能直接替换。下面是本版设计、资料核对和上电前检查，时钟与接口仍需实物验证。

## 供电与启动

对照 ST [DS13560 Rev 3](https://datasheet.lcsc.com/datasheet/pdf/3d64feb4cdc2a68a0c23eb6ae93b103c.pdf?productCode=C2829192) §3.7.1、图 3、表 12 和第 65 页图 15。器件库简称 VDD、VSS 的 13、14 脚分别兼作 VDDA、VSSA。G0B1 无独立 VCAP 脚。

|LQFP100 引脚|接法和检查|
|---|---|
|11 VBAT|无备份电池时接 3V3，C10 100 nF。|
|12 VREF+|3V3 经 FB1 的 0 Ω 引入 3V3A，C18 100 nF 与 C17 1 µF 并联。外部供参考时关闭 VREFBUF 输出。|
|13 VDD/VDDA、14 VSS/VSSA|3V3 和地，C9 100 nF 与 C14 4.7 µF 就近并联。|
|63 VSS、64 VDDIO2|地和 3V3，C11 100 nF 与 C12 4.7 µF 就近并联。VDDIO2 同时供 USB。不可在 VDD 无效时单独上电。|
|15 PF0、16 PF1|HSE 晶体 OSC_IN、OSC_OUT，25 MHz。C20、C21 各 12 pF 为暂定值，须结合实际晶体负载电容、寄生和起振裕量复核。|
|17 PF2|保留 NRST，复位按键对地，C19 100 nF。核查复位选项字节。|
|70 PA11、71 PA12|USB FS DM、DP，使用默认引脚，不启用 PA9/PA10 重映射。|
|73 PA13、74 PA14|SWDIO、SWCLK。PA14 兼作 BOOT0，复位时内部下拉。JP4 经 R36 的 1 kΩ 上拉进入系统维护，正常运行和使用 SWD 时断开。|

上电时先确认电源稳定，按当前 G0 HAL 使用 `HAL_PWREx_ConfigPVM` 配置 VDDIO2 监测并确认 I/O 已解除隔离。PB15 兼作 UCPD1_CC2，上电下拉状态受 PA10 电平影响。按表 12 注 3，在配置右后轮 PWM 前触发 `SYSCFG_CFGR1.UCPD1_STROBE` 释放下拉。PE12 开漏控制 MOTOR_EN_N，保持释放直至 PWM 占空比归零、四路方向稳定且急停检查完成。PE14 回读 PWM_OE_N，高电平表示输出禁止。台架首试断开动力，用示波器检查复位、下载、超时和急停时的输出。

## 复用分配

|功能|引脚和编号|外设|
|---|---|---|
|CAN1 RX / TX|PD0、PD1，78、79 脚|FDCAN1 AF3|
|CAN2 RX / TX|PB12、PB13，51、52 脚|FDCAN2 AF3|
|底板串口 TX / RX|PC4、PC5，33、34 脚|USART1 AF1|
|串口 A TX / RX|PC0、PC1，21、22 脚|USART6 AF4|
|串口 B TX / RX|PD8、PD9，59、60 脚|USART3 AF0，生成器保留 AF0|
|IMU SCK / MISO / MOSI|PC10、PC11、PC12，2、3、7 脚|SPI3 AF4，PE4 片选，PE5 中断|
|INA226 SCL / SDA|PB8、PB9，100、1 脚|I2C1 AF6，开漏，PE2 告警|
|5 V 分压采样|PA0，25 脚|ADC1_IN0，PC0 没有该 ADC 输入|
|运行灯、错误灯|PD10、PD11，61、62 脚|GPIO 高电平点亮|

|轮位|编码器 A / B，CH1 / CH2|PWM|方向|
|---|---|---|---|
|FL|TIM4 PB6 / PB7 AF9|TIM16 CH1 PA6 AF5|PA5|
|RL|TIM3 PB4 / PB5 AF1|TIM17 CH1 PA7 AF5|PB0|
|FR|TIM2 PA15 / PB3 AF2|TIM15 CH1 PB14 AF5|PE13|
|RR|TIM1 PC8 / PC9 AF2|TIM15 CH2 PB15 AF5|PE15|

四个支持正交编码的定时器各自独占一对 CH1 / CH2，按 RM0444 §21.3.22、§22.3.15 设 SMS=011、PSC=0，启用双通道边沿计数，按实际编码器设置滤波、极性和每圈四倍频计数。编码器默认 3.3 V。切换 5 V 前核实输出结构、输入容限、外部上拉及断电倒灌。四路 PWM 分布在三个定时器上，60 MHz 下 PSC=0、ARR=3749 可生成 16 kHz 边沿对齐波形。未保证三个定时器同时起相。

## 原厂 CAN FD 维护

Core J4 使用系统 ROM 指定的 PD0、PD1，应用和引导共用 U7。配置应用 FDCAN1 前按 DS13560 表 12 核对 UCPD2 下拉和 STROBE。Core J5 的 PB12、PB13 只用于应用 FDCAN2。引导期间 ROM 会检测 SPI2 和 I²C2，PB13 经 R37 的 4.7 kΩ 上拉，避免 CAN2 持续显性。电机使能与回读避开 PB10、PB11。R38 的 10 kΩ 上拉让 IMU_CS 在主控未接管时保持无效。

首次装配用 SWD 确认 BOOT_LOCK、nBOOT1 与 nBOOT_SEL，实际升级时断开调试器和电机动力，按[原厂引导步骤](../../rover-bench/references/CAN升级.md)操作。升级用 250 kbit/s 仲裁和 1 Mbit/s 数据段，FD+BRS。以下时钟计划只适用于应用程序。

## 时钟与 FDCAN

按 DS13560 表 47，电压调节 Range 1，HSE 25 MHz 经 M=5、N=48 得 VCO 240 MHz。R=4 得 SYSCLK 60 MHz，Q=5 得 USB 48 MHz。AHB、APB 和 FDCAN 公共分频均取 1，FDCAN 时钟源选择 PCLK1。USB 选择 PLLQ，使用当前 HAL 的 `RCC_USBCLKSOURCE_PLL`。RM0444 Rev 5 的 USBSEL 编码与当前 HAL 定义存在差异，固件移植前按目标芯片勘误和最新版手册再核定，勿硬编码旧寄存器值。

|速率|分频|段 1|段 2|SJW|采样点|
|---|---:|---:|---:|---:|---:|
|仲裁 125 / 250 / 500 / 1000 kbit/s|8 / 4 / 2 / 1|47|12|4|80%|
|数据 2 Mbit/s|1|22|7|4|76.67%|
|数据 5 Mbit/s|1|8|3|2|75%|

以上为 HAL 实际计数，寄存器编码另有减一规则。两路控制器均可用，`can.bus` 选择四轮共用的总线，默认 1。每路接收 FIFO 深度、四轮集中回报和调度见[选型案例](../../rover-select/references/cases.md)。5 Mbit/s 仅表示时钟整除，需结合收发器环路延迟、延迟补偿、线长、支线、终端及对端能力做误码和温度试验。

## 重做核查

[g0.py](../scripts/g0.py) 维护 100 个物理脚、52 个已接引脚及 27 个 AF 分配。[header.py](../scripts/header.py) 生成 [rover.h](../../../output/hardware/rover.h)。常规 `test` 运行[引脚和时钟回归](../../rover-project/tests/test_g0.py)，不需要联网。

独立复核用 ST 的[封装 XML](https://raw.githubusercontent.com/STMicroelectronics/STM32_open_pin_data/45c04599e2e0a788c5ed9b6218dc5a28a36041f7/mcu/STM32G0B1V%28B-C-E%29Tx.xml)、[GPIO XML](https://raw.githubusercontent.com/STMicroelectronics/STM32_open_pin_data/45c04599e2e0a788c5ed9b6218dc5a28a36041f7/mcu/IP/GPIO-STM32G0Bx_gpio_v1_0_Modes.xml)、[CMSIS 器件头](https://raw.githubusercontent.com/STMicroelectronics/cmsis-device-g0/7c77b7cbcee497dfbb5cc08f9562a80515e78013/Include/stm32g0b1xx.h)，分别另存到 `output/.work/st`。在根目录运行以下命令，脚本检查默认引脚、复用、专用信号及 CMSIS 编码器实例。

```powershell
./skills/runtime/python/python.exe -IB -X utf8 skills/rover-eda/scripts/g0.py output/.work/st/mcu.xml output/.work/st/af.xml output/.work/st/stm32g0b1xx.h
```

参考 [RM0444 Rev 5](https://www.stmcu.jp/wp/wp-content/uploads/2018/12/RM0444_Rev5.pdf) §5.4.4、§5.4.22、§7.3.13、§36.4.3、§36.4.7，实查文本取自 [Keil STM32G0xx_DFP 1.5.0](https://www.keil.com/pack/Keil.STM32G0xx_DFP.1.5.0.pack) 的 Documentation/RM0444.pdf。核对 [ST HAL 时钟定义](https://github.com/STMicroelectronics/stm32g0xx-hal-driver/blob/289ef6c8ff0922878e99d253f29be76851f8f28e/Inc/stm32g0xx_hal_rcc_ex.h)及[电源驱动](https://github.com/STMicroelectronics/stm32g0xx-hal-driver/blob/289ef6c8ff0922878e99d253f29be76851f8f28e/Src/stm32g0xx_hal_pwr_ex.c)。按驱动说明，RM0444 Rev 6 及以后将旧 USV、IOSV、PVMENUSB 合并到 PVM_VDDIO2，移植时使用匹配版本的 HAL 与 CMSIS。
