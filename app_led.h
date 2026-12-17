#ifndef APP_LED_H_
#define APP_LED_H_

#include "tl_common.h"

/* Track explicit module power changes and refresh both lights after power-on. */
void app_led_set_module_power(u8 on);

/* Called in the main loop after SOC, BLE and battery inputs are updated. */
void app_led_poll(u8 ota_active, u8 soc_starting, u8 software_on, u8 ble_connected,
                  u8 usb_powered, u8 battery_percent);

#endif
