/* STM32G0B1VET6. Generated from skills/rover-eda/scripts. Change the contract and rebuild.
   Pin and clock plan only. The firmware has not been ported or run yet. */
#pragma once

#define ROVER_MODE_PWM 1
#define ROVER_WHEEL_DIAMETER_MM 150
#define ROVER_TRACK_MM 410
#define ROVER_RATED_WHEEL_RPM 200
#define ROVER_ENCODER_CPR_X4 600
#define ROVER_PWM_HZ 16000
#define ROVER_CAN_BUS 1
#define ROVER_HOST_UART_BAUD 115200 /* J1 pin 3 TX, pin 5 RX. 3.3 V 8N1. */
#define ROVER_CAN_NODES {1, 2, 3, 4}   /* FL FR RL RR */

/* HSE crystal, VOS range 1, AHB/APB /1. USB from PLLQ. FDCAN from PCLK1 /1. */
#define ROVER_HSE_HZ 25000000
#define ROVER_PLL_M 5
#define ROVER_PLL_N 48
#define ROVER_PLL_R 4
#define ROVER_PLL_Q 5
#define ROVER_SYSCLK_HZ 60000000
#define ROVER_USB_HZ 48000000
#define ROVER_FDCAN_KERNEL_HZ 60000000

#define ROVER_FDCAN_125K {8, 47, 12, 4}   /* HAL prescaler, seg1, seg2, sjw */
#define ROVER_FDCAN_250K {4, 47, 12, 4}   /* HAL prescaler, seg1, seg2, sjw */
#define ROVER_FDCAN_500K {2, 47, 12, 4}   /* HAL prescaler, seg1, seg2, sjw */
#define ROVER_FDCAN_1M {1, 47, 12, 4}   /* HAL prescaler, seg1, seg2, sjw */
#define ROVER_FDCAN_DATA_2M {1, 22, 7, 4}   /* HAL prescaler, seg1, seg2, sjw */
#define ROVER_FDCAN_DATA_5M {1, 8, 3, 2}   /* HAL prescaler, seg1, seg2, sjw */

/* Configure VDDIO2 and clear the UCPD1 pull-down on PB15 before enabling PWM.
   Check UCPD2 pull-downs on PD0/PD1 before enabling application FDCAN1.
   J4 ROM maintenance uses AN5405 FD+BRS 250k/1M, independent of application timing.
   JP4 open in normal service. PE12 stays released until the local enable checks pass.
   X(name, port, pin, alternate function or -1, function, LQFP100 pin) */
#define ROVER_PINS(X) \
  X(I2C_SDA    ,B,  9,  6, "I2C1_SDA", 1) \
  X(IMU_SCK    ,C, 10,  4, "SPI3_SCK", 2) \
  X(IMU_MISO   ,C, 11,  4, "SPI3_MISO", 3) \
  X(IMU_CS     ,E,  4, -1, "output, high = idle", 4) \
  X(IMU_INT    ,E,  5, -1, "input, EXTI5", 5) \
  X(IMU_MOSI   ,C, 12,  4, "SPI3_MOSI", 7) \
  X(UA_TX      ,C,  0,  4, "USART6_TX", 21) \
  X(UA_RX      ,C,  1,  4, "USART6_RX", 22) \
  X(ADC_5V     ,A,  0, -1, "ADC1_IN0, 5 V rail / 2", 25) \
  X(DIR_FL     ,A,  5, -1, "output", 30) \
  X(PWM_FL     ,A,  6,  5, "TIM16_CH1", 31) \
  X(PWM_RL     ,A,  7,  5, "TIM17_CH1", 32) \
  X(HOST_TX    ,C,  4,  1, "USART1_TX", 33) \
  X(HOST_RX    ,C,  5,  1, "USART1_RX", 34) \
  X(DIR_RL     ,B,  0, -1, "output", 35) \
  X(MOTOR_EN_N ,E, 12, -1, "open drain, low = request enable", 45) \
  X(DIR_FR     ,E, 13, -1, "output", 46) \
  X(PWM_OE_N   ,E, 14, -1, "input, high = outputs off or E-stop open", 47) \
  X(DIR_RR     ,E, 15, -1, "output", 48) \
  X(CAN2_RX    ,B, 12,  3, "FDCAN2_RX", 51) \
  X(CAN2_TX    ,B, 13,  3, "FDCAN2_TX", 52) \
  X(PWM_FR     ,B, 14,  5, "TIM15_CH1", 53) \
  X(PWM_RR     ,B, 15,  5, "TIM15_CH2", 54) \
  X(UB_TX      ,D,  8,  0, "USART3_TX", 59) \
  X(UB_RX      ,D,  9,  0, "USART3_RX", 60) \
  X(LED_RUN    ,D, 10, -1, "output, high = on", 61) \
  X(LED_ERR    ,D, 11, -1, "output, high = on", 62) \
  X(USB_DM     ,A, 11, -1, "USB FS DM", 70) \
  X(USB_DP     ,A, 12, -1, "USB FS DP", 71) \
  X(SWDIO      ,A, 13, -1, "SYS_SWDIO", 73) \
  X(SWCLK      ,A, 14, -1, "SYS_SWCLK / BOOT0", 74) \
  X(ENC_FR_A   ,A, 15,  2, "TIM2_CH1", 75) \
  X(ENC_RR_A   ,C,  8,  2, "TIM1_CH1", 76) \
  X(ENC_RR_B   ,C,  9,  2, "TIM1_CH2", 77) \
  X(CAN1_RX    ,D,  0,  3, "FDCAN1_RX", 78) \
  X(CAN1_TX    ,D,  1,  3, "FDCAN1_TX", 79) \
  X(ENC_FR_B   ,B,  3,  2, "TIM2_CH2", 91) \
  X(ENC_RL_A   ,B,  4,  1, "TIM3_CH1", 92) \
  X(ENC_RL_B   ,B,  5,  1, "TIM3_CH2", 93) \
  X(INA_ALERT  ,E,  2, -1, "input, active low, EXTI2", 96) \
  X(ENC_FL_A   ,B,  6,  9, "TIM4_CH1", 98) \
  X(ENC_FL_B   ,B,  7,  9, "TIM4_CH2", 99) \
  X(I2C_SCL    ,B,  8,  6, "I2C1_SCL", 100)
