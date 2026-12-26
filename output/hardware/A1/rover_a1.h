/* Generated from skills/rover-eda/scripts. Do not edit, change the contract and rebuild.
   Pin map only. The A1 firmware has not been ported or run yet. */
#pragma once

#define ROVER_REV "A1"
#define ROVER_MODE_PWM 1
#define ROVER_WHEEL_DIAMETER_MM 150
#define ROVER_TRACK_MM 410
#define ROVER_RATED_WHEEL_RPM 200
#define ROVER_ENCODER_CPR_X4 600
#define ROVER_PWM_HZ 16000
#define ROVER_CAN_NODES {1, 2, 3, 4}   /* FL FR RL RR */
#define ROVER_HSE_HZ 25000000
#define ROVER_FDCAN_KERNEL_HZ 80000000

#define ROVER_FDCAN_125K {8, 63, 16, 16}   /* prescaler, seg1, seg2, sjw */
#define ROVER_FDCAN_250K {4, 63, 16, 16}   /* prescaler, seg1, seg2, sjw */
#define ROVER_FDCAN_500K {2, 63, 16, 16}   /* prescaler, seg1, seg2, sjw */
#define ROVER_FDCAN_1M {1, 63, 16, 16}   /* prescaler, seg1, seg2, sjw */
#define ROVER_FDCAN_DATA_2M {1, 29, 10, 10}   /* prescaler, seg1, seg2, sjw */
#define ROVER_FDCAN_DATA_5M {1, 11, 4, 4}   /* prescaler, seg1, seg2, sjw */

/* X(name, port, pin, alternate function or -1, function, LQFP100 pin) */
#define ROVER_A1_PINS(X) \
  X(IMU_SCK    ,E,  2,  5, "SPI4_SCK", 1) \
  X(IMU_INT    ,E,  3, -1, "input", 2) \
  X(IMU_CS     ,E,  4, -1, "output, high = idle", 3) \
  X(IMU_MISO   ,E,  5,  5, "SPI4_MISO", 4) \
  X(IMU_MOSI   ,E,  6,  5, "SPI4_MOSI", 5) \
  X(ADC_5V     ,C,  0, -1, "analog, 5 V rail / 2", 15) \
  X(UA_TX      ,A,  0,  8, "UART4_TX", 22) \
  X(UA_RX      ,A,  1,  8, "UART4_RX", 23) \
  X(HOST_TX    ,A,  2,  7, "USART2_TX", 24) \
  X(HOST_RX    ,A,  3,  7, "USART2_RX", 25) \
  X(DIR_FL     ,E,  8, -1, "output", 38) \
  X(PWM_FL     ,E,  9,  1, "TIM1_CH1", 39) \
  X(DIR_RL     ,E, 10, -1, "output", 40) \
  X(PWM_RL     ,E, 11,  1, "TIM1_CH2", 41) \
  X(DIR_FR     ,E, 12, -1, "output", 42) \
  X(PWM_FR     ,E, 13,  1, "TIM1_CH3", 43) \
  X(PWM_RR     ,E, 14,  1, "TIM1_CH4", 44) \
  X(DIR_RR     ,E, 15, -1, "output", 45) \
  X(MOTOR_EN_N ,B, 10, -1, "open drain, low = request enable", 46) \
  X(PWM_OE_N   ,B, 11, -1, "input, high = outputs off or E-stop open", 47) \
  X(CAN2_RX    ,B, 12,  9, "FDCAN2_RX", 51) \
  X(CAN2_TX    ,B, 13,  9, "FDCAN2_TX", 52) \
  X(CAN3_RX    ,D, 12,  5, "FDCAN3_RX", 59) \
  X(CAN3_TX    ,D, 13,  5, "FDCAN3_TX", 60) \
  X(LED_RUN    ,D, 14, -1, "output, high = on", 61) \
  X(LED_ERR    ,D, 15, -1, "output, high = on", 62) \
  X(ENC_RR_A   ,C,  6,  3, "TIM8_CH1", 63) \
  X(ENC_RR_B   ,C,  7,  3, "TIM8_CH2", 64) \
  X(USB_DM     ,A, 11, -1, "USB OTG_HS, FS PHY", 70) \
  X(USB_DP     ,A, 12, -1, "USB OTG_HS, FS PHY", 71) \
  X(SWDIO      ,A, 13, -1, "SWD", 72) \
  X(SWCLK      ,A, 14, -1, "SWD", 76) \
  X(ENC_FR_A   ,A, 15,  1, "TIM2_CH1", 77) \
  X(UB_TX      ,C, 10,  7, "USART3_TX", 78) \
  X(UB_RX      ,C, 11,  7, "USART3_RX", 79) \
  X(CAN1_RX    ,D,  0,  9, "FDCAN1_RX", 81) \
  X(CAN1_TX    ,D,  1,  9, "FDCAN1_TX", 82) \
  X(ENC_FR_B   ,B,  3,  1, "TIM2_CH2", 89) \
  X(ENC_RL_A   ,B,  4,  2, "TIM3_CH1", 90) \
  X(ENC_RL_B   ,B,  5,  2, "TIM3_CH2", 91) \
  X(ENC_FL_A   ,B,  6,  2, "TIM4_CH1", 92) \
  X(ENC_FL_B   ,B,  7,  2, "TIM4_CH2", 93) \
  X(I2C_SCL    ,B,  8,  4, "I2C1_SCL", 95) \
  X(I2C_SDA    ,B,  9,  4, "I2C1_SDA", 96) \
  X(INA_ALERT  ,E,  0, -1, "input, active low", 97)
