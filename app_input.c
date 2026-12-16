/********************************************************************************************************
 * @file    app_input.c
 *
 * @brief   GPIO 输入检测模块 — 带软件去抖
 *
 *          去抖算法: 连续采样 N 次一致才确认状态变化
 *          N = DEBOUNCE_MS / POLL_INTERVAL_MS
 *
 *******************************************************************************************************/
#include "tl_common.h"
#include "drivers.h"
#include "app_config.h"
#include "app_input.h"
#include "app_ctrl.h"
#include "app_adc_mon.h"

extern u8 customCtrlLogCCC[2];

/* 去抖参数 */
#define POLL_INTERVAL_US   10000u   /* 10ms 采样一次 */
#define DEBOUNCE_SAMPLES   3u       /* 连续 3 次一致 = 30ms 去抖 */

/* 去抖状态 */
typedef struct
{
    u8 raw;         /* 最新原始值 */
    u8 stable;      /* 去抖后的稳定值 */
    u8 cnt;         /* 连续一致计数器 */
} debounce_t;

static debounce_t s_key;        /* PA7: 按键 */
static debounce_t s_hall;       /* PC2: Hall input; report electrical level. */
static u8 s_hall_reported, s_usb_reported;

static u32 s_poll_tick;

static void debounce_update(debounce_t *d, u8 raw, const char *name)
{
    d->raw = raw;
    if (raw == d->stable)
    {
        d->cnt = 0;
        return;
    }
    if (++d->cnt >= DEBOUNCE_SAMPLES)
    {
        if (name)
            BLE_LOG_D("[INPUT] %s: %d -> %d", name, d->stable, raw);
        d->stable = raw;
        d->cnt    = 0;
    }
}

void app_input_init(void)
{
    /* 硬件 GPIO 已在 app.c user_init_normal 中初始化 */
    s_key.stable    = gpio_read(GPIO_KEY);
    s_hall.stable   = gpio_read(GPIO_HALL_IN);
    s_hall_reported = s_usb_reported = 0xff;
    s_poll_tick     = 0;
}

void app_input_poll(void)
{
    u8 report = g_ble_connected && (customCtrlLogCCC[0] & 1);
    if (!report)
        s_hall_reported = s_usb_reported = 0xff;

    u32 now = clock_time();
    if (s_poll_tick == 0)
    {
        s_poll_tick = now;
    }
    if (!clock_time_exceed(s_poll_tick, POLL_INTERVAL_US))
    {
        return;
    }
    s_poll_tick = now;

    debounce_update(&s_key,    gpio_read(GPIO_KEY),         "KEY");
    debounce_update(&s_hall,   gpio_read(GPIO_HALL_IN),     NULL);
    if (report && s_hall_reported != s_hall.stable)
    {
        s_hall_reported = s_hall.stable;
        BLE_LOG_D("[HALL] PC2=%d", s_hall_reported);
    }
    u8 usb = app_adc_mon_is_usb_det();
    if (report && s_usb_reported != usb)
    {
        s_usb_reported = usb;
        BLE_LOG_D("[USB] %s", usb ? "plugged" : "unplugged");
    }
}

// u8 app_input_is_charging(void)
// {
//     /* 高电平 = 充电中 (见 app_config.h 注释) */
//     return s_charge.stable ? 1 : 0;
// }

// u8 app_input_is_usb_inserted(void)
// {
//     /* 高电平 = 已插入 */
//     return s_usb.stable ? 1 : 0;
// }

u8 app_input_is_key_pressed(void)
{
    /* 低电平 = 按下 */
    return s_key.stable ? 0 : 1;
}
