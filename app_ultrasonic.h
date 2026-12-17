/********************************************************************************************************
 * @file    app_ultrasonic.h
 *
 * @brief   Ultrasonic module driver — GPIO bit-bang UART (独立于硬件 UART，不干扰 SOC 串口)
 *
 * @details 协议定义见 docs/UART_超声波模组_10_9.md
 *          物理层: PD7(TX) PD6(RX), 115200 8N1, GPIO bit-bang
 *
 *******************************************************************************************************/
#ifndef APP_ULTRASONIC_H_
#define APP_ULTRASONIC_H_

#include "tl_common.h"

/* --- 协议常量 --- */
/* 应答状态 */
#define ULTRA_STATUS_OK 0x00

#define ULTRA_HEAD      0xAA

#define ULTRA_CMD_25K   0x01  // 配置 25KHz
#define ULTRA_CMD_30K   0x02  // 配置 30KHz
#define ULTRA_CMD_DUAL  0x03  // 配置 25K+30KHz
#define ULTRA_CMD_TRANS 0x04  // 变压器控制 (DATA[0]=0关 1开)
#define ULTRA_CMD_EMIT  0x05  // 发射控制   (DATA[0]=0停 1发)
#define ULTRA_CMD_RGB1  0x06
#define ULTRA_CMD_RGB2  0x07
#define ULTRA_LOW_BATTERY_PERCENT 15u

enum {
    ULTRA_OK = 0,
    ULTRA_TIMEOUT = -1,
    ULTRA_BAD_REPLY = -2,
    ULTRA_REJECTED = -3,
    ULTRA_BUSY = -4,
    ULTRA_BAD_PARAM = -5,
    ULTRA_NOT_READY = -6,
};

/* --- 对外 API --- */

/**
 * @brief     初始化超声波模块 GPIO
 */
void app_ultrasonic_init(void);
/* Begin/poll are used by BLE, so waiting for an ACK does not block its loop. */
int app_ultrasonic_begin(u8 cmd, const u8 *data, u8 len);
int app_ultrasonic_poll(u8 *module_status);
u8 app_ultrasonic_busy(void);
void app_ultrasonic_cancel(void);
/**
 * @brief     发送无数据指令（配置频率类）
 * @param cmd ULTRA_CMD_xxx
 * @return    ULTRA_OK or a negative ULTRA_* error
 */
int app_ultrasonic_cmd_no_data(u8 cmd);

/**
 * @brief     发送带 1 字节数据指令（变压器/发射控制）
 * @return    ULTRA_OK or a negative ULTRA_* error
 */
int app_ultrasonic_cmd_1byte(u8 cmd, u8 val);

/* RGB1: SOC startup, then software power and Bluetooth connection status. */
typedef enum {
    ULTRA_RGB1_SOC_BOOTING,
    ULTRA_RGB1_SW_OFF_BLE_CONNECTED,
    ULTRA_RGB1_SW_OFF_BLE_DISCONNECTED,
    ULTRA_RGB1_SW_ON_BLE_CONNECTED,
    ULTRA_RGB1_SW_ON_BLE_DISCONNECTED,
    ULTRA_RGB1_OTA_ACTIVE,
} app_ultrasonic_rgb1_state_t;

/* Call from the main loop: waits up to 100 ms for ACK; returns ULTRA_*.
 * If another UART request is pending, returns ULTRA_BUSY without sending. */
int app_ultrasonic_set_rgb1_state(app_ultrasonic_rgb1_state_t state);

/* RGB2: usb_powered is 0 or 1, battery_percent is 0-100 when on battery.
 * USB is green; on battery, below 15% blinks red, otherwise solid red.
 * Uses the same ACK and busy behavior as the RGB1 setter. */
int app_ultrasonic_set_rgb2_power(u8 usb_powered, u8 battery_percent);

/**
 * @brief     完整开启超声波发射流程：设置频率 → 变压器开 → 发射
 * @param freq_cmd ULTRA_CMD_25K / ULTRA_CMD_30K / ULTRA_CMD_DUAL
 * @return    0=成功
 */
int app_ultrasonic_start_emit(u8 freq_cmd);

/**
 * @brief     停止发射并关闭变压器
 * @return    0=成功
 */
int app_ultrasonic_stop_emit(void);

/**
 * @brief     控制超声波模组供电 (GPIO_ULT_SWITCH)
 * @param on  1=开启供电, 0=关闭供电
 */
void app_ultrasonic_set_power(u8 on);

#endif /* APP_ULTRASONIC_H_ */
