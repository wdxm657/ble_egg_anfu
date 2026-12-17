#include "app_led.h"
#include "drivers.h"
#include "app_ultrasonic.h"

#define LED_RETRY_US 500000u
#define LED_UNKNOWN 0xffu

typedef struct {
    u8 applied;
    u8 last_attempt;
    u32 attempt_tick;
} led_state_t;

_attribute_data_retention_ static led_state_t rgb1 = {LED_UNKNOWN, LED_UNKNOWN, 0};
_attribute_data_retention_ static led_state_t rgb2 = {LED_UNKNOWN, LED_UNKNOWN, 0};
_attribute_data_retention_ static u8 module_powered = 1;

void app_led_set_module_power(u8 on)
{
    if (module_powered == on)
        return;
    module_powered = on;
    rgb1.applied = rgb1.last_attempt = LED_UNKNOWN;
    rgb2.applied = rgb2.last_attempt = LED_UNKNOWN;
}

static u8 should_send(const led_state_t *led, u8 desired)
{
    return led->applied != desired &&
           (led->last_attempt != desired || clock_time_exceed(led->attempt_tick, LED_RETRY_US));
}

static void record_result(led_state_t *led, u8 desired, int result)
{
    led->last_attempt = desired;
    led->attempt_tick = clock_time();
    /* The board may have acted even if its reply was lost. */
    led->applied = result == ULTRA_OK ? desired : LED_UNKNOWN;
}

void app_led_poll(u8 ota_active, u8 soc_starting, u8 software_on, u8 ble_connected,
                  u8 usb_powered, u8 battery_percent)
{
    if (!module_powered || app_ultrasonic_busy())
        return;

    app_ultrasonic_rgb1_state_t state1;
    if (ota_active)
        state1 = ULTRA_RGB1_OTA_ACTIVE;
    else if (soc_starting)
        state1 = ULTRA_RGB1_SOC_BOOTING;
    else if (software_on)
        state1 = ble_connected ? ULTRA_RGB1_SW_ON_BLE_CONNECTED : ULTRA_RGB1_SW_ON_BLE_DISCONNECTED;
    else
        state1 = ble_connected ? ULTRA_RGB1_SW_OFF_BLE_CONNECTED : ULTRA_RGB1_SW_OFF_BLE_DISCONNECTED;

    /* Cache the rendered state, so battery percentage changes within a band
     * do not send new commands. Give each light its own retry delay. */
    u8 state2 = usb_powered ? 2 : (battery_percent < ULTRA_LOW_BATTERY_PERCENT);
    if (should_send(&rgb1, state1))
        record_result(&rgb1, state1, app_ultrasonic_set_rgb1_state(state1));
    else if (should_send(&rgb2, state2))
        record_result(&rgb2, state2, app_ultrasonic_set_rgb2_power(usb_powered, battery_percent));
}
