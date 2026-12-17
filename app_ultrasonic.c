/* See docs/UART_超声波模组_10_9.md. The SDK software UART is independent of SoC UART. */
#include "tl_common.h"
#include "drivers.h"
#include "stack/ble/ble.h"
#include "software_uart.h"
#include "app_config.h"
#include "app_ctrl.h"
#include "app_ultrasonic.h"

#define ULTRA_TIMEOUT_US 100000u
#define ULTRA_WARMUP_US 50000u
#define ULTRA_RX_MASK 31u
#define ULTRA_LED_BLINK_HZ 2u

enum {
    ULTRA_LED_SOLID = 1,
    ULTRA_LED_BLINK = 2,
    ULTRA_LED_RED = 1u << 0,
    ULTRA_LED_GREEN = 1u << 1,
    ULTRA_LED_BLUE = 1u << 2,
    ULTRA_LED_WHITE = ULTRA_LED_RED | ULTRA_LED_GREEN | ULTRA_LED_BLUE,
};

/* The SDK reserves four bytes in front of the payload. Buffer at least one
 * full ACK before copying to the ring; the callback also fires after RX idle. */
static u8 rx_fifo[4 + 12];
static volatile u8 rx_ring[ULTRA_RX_MASK + 1];
static volatile u8 rx_head, rx_tail, rx_overflow;
static u8 pending_cmd, reply[5], reply_len, malformed, powered, warming_up;
static u32 sent_at, powered_at;

static u8 checksum(const u8 *p, u8 n)
{
    u8 sum = 0;
    while (n--)
        sum += *p++;
    return sum;
}

_attribute_ram_code_ static int ultra_rx_callback(void)
{
    for (u8 i = 0; i < rx_fifo[0]; ++i)
    {
        u8 next = (rx_head + 1) & ULTRA_RX_MASK;
        if (next == rx_tail)
        {
            rx_overflow = 1;
            break;
        }
        rx_ring[rx_head] = rx_fifo[4 + i];
        rx_head = next;
    }
    soft_uart_RxSetFifo(rx_fifo, sizeof(rx_fifo));
    return 0;
}

void app_ultrasonic_init(void)
{
    extern int blc_sdk_adv(void);
    extern void blc_ll_SoftUartisRfState(int us);
    soft_uart_rx_handler(ultra_rx_callback);
    soft_uart_sdk_adv_handler(blc_sdk_adv);
    soft_uart_SoftUartisRfState_handler(blc_ll_SoftUartisRfState);
    soft_uart_RxSetFifo(rx_fifo, sizeof(rx_fifo));
    soft_uart_init();
    soft_uart_dis();
    powered = 1; /* app.c turns the module on during board initialization. */
}

void app_ultrasonic_cancel(void)
{
    if (pending_cmd)
        soft_uart_dis();
    pending_cmd = 0;
}

void app_ultrasonic_set_power(u8 on)
{
    if (!on)
    {
        app_ultrasonic_cancel();
        gpio_set_output_en(SOFT_UART_TX_IO, 0);
        gpio_setup_up_down_resistor(SOFT_UART_TX_IO, PM_PIN_UP_DOWN_FLOAT);
        gpio_setup_up_down_resistor(SOFT_UART_RX_IO, PM_PIN_UP_DOWN_FLOAT);
    }
    else if (!powered)
    {
        powered_at = clock_time();
        warming_up = 1;
    }
    gpio_write(GPIO_ULT_SWITCH, on != 0);
    powered = on != 0;
    BLE_LOG_D("[ULTRA] power=%d", powered);
}

int app_ultrasonic_begin(u8 cmd, const u8 *data, u8 len)
{
    u8 frame[7] = {ULTRA_HEAD, cmd, len};
    if (pending_cmd)
        return ULTRA_BUSY;
    if (!powered)
        return ULTRA_NOT_READY;
    if (warming_up)
    {
        if (!clock_time_exceed(powered_at, ULTRA_WARMUP_US))
            return ULTRA_NOT_READY;
        warming_up = 0;
    }
    if ((cmd >= ULTRA_CMD_25K && cmd <= ULTRA_CMD_DUAL && !len) ||
        ((cmd == ULTRA_CMD_TRANS || cmd == ULTRA_CMD_EMIT) && len == 1 && data && data[0] <= 1) ||
        ((cmd == ULTRA_CMD_RGB1 || cmd == ULTRA_CMD_RGB2) && len == 3 && data &&
         (data[0] == 0 || (data[0] <= 2 && data[1] && data[1] <= 7 &&
                           (data[0] != 2 || (data[2] >= 1 && data[2] <= 50))))))
    {
        if (len)
            memcpy(&frame[3], data, len);
    }
    else
        return ULTRA_BAD_PARAM;

    frame[3 + len] = checksum(frame, 3 + len);
    rx_head = rx_tail = rx_overflow = reply_len = malformed = 0;
    /* Re-arm after possible BLE retention sleep, before the module can reply. */
    soft_uart_init();
    soft_uart_RxSetFifo(rx_fifo, sizeof(rx_fifo));
    pending_cmd = cmd;
    soft_uart_send(frame, 4 + len);
    sent_at = clock_time();
    BLE_LOG_D("[ULTRA] TX %02x len=%d data=%02x %02x %02x sum=%02x", cmd, len,
              len > 0 ? data[0] : 0, len > 1 ? data[1] : 0, len > 2 ? data[2] : 0, frame[3 + len]);
    return ULTRA_OK;
}

int app_ultrasonic_poll(u8 *module_status)
{
    if (!pending_cmd)
        return ULTRA_NOT_READY;
    while (rx_tail != rx_head)
    {
        u8 byte = rx_ring[rx_tail];
        rx_tail = (rx_tail + 1) & ULTRA_RX_MASK;
        if (!reply_len && byte != ULTRA_HEAD)
        {
            malformed = 1;
            continue;
        }
        reply[reply_len++] = byte;
        u8 legacy_ack = 0;
#if ULTRA_TRANS_ACK_COMPAT
        legacy_ack = reply_len >= 2 && pending_cmd == ULTRA_CMD_TRANS && reply[1] == ULTRA_CMD_DUAL;
#endif
        /* Legacy firmware changes the CMD byte but computes CHECK with the original CMD. */
        if ((reply_len == 2 && byte != pending_cmd && !legacy_ack) || (reply_len == 3 && byte != 1) ||
            (reply_len == 5 &&
             (byte != (u8)(checksum(reply, 4) + (legacy_ack ? ULTRA_CMD_TRANS - ULTRA_CMD_DUAL : 0)) ||
              reply[3] > 2)))
        {
            malformed = 1;
            reply_len = (byte == ULTRA_HEAD) ? 1 : 0;
            continue;
        }
        if (reply_len == 5)
        {
            app_ultrasonic_cancel();
            if (module_status)
                *module_status = reply[3];
            BLE_LOG_D("[ULTRA] RX %02x %02x %02x %02x %02x", reply[0], reply[1], reply[2], reply[3], reply[4]);
            return reply[3] == 0 ? ULTRA_OK : ULTRA_REJECTED;
        }
    }
    if (!clock_time_exceed(sent_at, ULTRA_TIMEOUT_US) && !rx_overflow)
        return ULTRA_BUSY;
    int rc = malformed || reply_len || rx_overflow ? ULTRA_BAD_REPLY : ULTRA_TIMEOUT;
    BLE_LOG_D("[ULTRA] cmd=%02x %s", pending_cmd, rc == ULTRA_BAD_REPLY ? "invalid reply" : "timeout (100 ms)");
    app_ultrasonic_cancel();
    return rc;
}

u8 app_ultrasonic_busy(void)
{
    return pending_cmd != 0;
}

static int transact(u8 cmd, const u8 *data, u8 len)
{
    int rc = app_ultrasonic_begin(cmd, data, len);
    if (!rc)
        do { rc = app_ultrasonic_poll(NULL); } while (rc == ULTRA_BUSY);
    return rc;
}

int app_ultrasonic_cmd_no_data(u8 cmd)
{
    return transact(cmd, NULL, 0);
}

int app_ultrasonic_cmd_1byte(u8 cmd, u8 val)
{
    return transact(cmd, &val, 1);
}

static int set_led(u8 cmd, u8 color, u8 blink)
{
    const u8 data[] = {blink ? ULTRA_LED_BLINK : ULTRA_LED_SOLID,
                       color, blink ? ULTRA_LED_BLINK_HZ : 0};
    return transact(cmd, data, sizeof(data));
}

int app_ultrasonic_set_rgb1_state(app_ultrasonic_rgb1_state_t state)
{
    switch (state)
    {
    case ULTRA_RGB1_OTA_ACTIVE:
        return set_led(ULTRA_CMD_RGB1, ULTRA_LED_WHITE, 1);
    case ULTRA_RGB1_SOC_BOOTING:
        return set_led(ULTRA_CMD_RGB1, ULTRA_LED_WHITE, 0);
    case ULTRA_RGB1_SW_OFF_BLE_CONNECTED:
        return set_led(ULTRA_CMD_RGB1, ULTRA_LED_BLUE, 0);
    case ULTRA_RGB1_SW_OFF_BLE_DISCONNECTED:
        return set_led(ULTRA_CMD_RGB1, ULTRA_LED_BLUE, 1);
    case ULTRA_RGB1_SW_ON_BLE_CONNECTED:
        return set_led(ULTRA_CMD_RGB1, ULTRA_LED_GREEN, 0);
    case ULTRA_RGB1_SW_ON_BLE_DISCONNECTED:
        return set_led(ULTRA_CMD_RGB1, ULTRA_LED_GREEN, 1);
    default:
        return ULTRA_BAD_PARAM;
    }
}

int app_ultrasonic_set_rgb2_power(u8 usb_powered, u8 battery_percent)
{
    if (usb_powered > 1 || (!usb_powered && battery_percent > 100))
        return ULTRA_BAD_PARAM;
    if (usb_powered)
        return set_led(ULTRA_CMD_RGB2, ULTRA_LED_GREEN, 0);
    return set_led(ULTRA_CMD_RGB2, ULTRA_LED_RED, battery_percent < ULTRA_LOW_BATTERY_PERCENT);
}

int app_ultrasonic_start_emit(u8 freq_cmd)
{
    int rc = app_ultrasonic_cmd_no_data(freq_cmd);
    if (!rc)
        rc = app_ultrasonic_cmd_1byte(ULTRA_CMD_TRANS, 1);
    if (!rc)
        rc = app_ultrasonic_cmd_1byte(ULTRA_CMD_EMIT, 1);
    return rc;
}

int app_ultrasonic_stop_emit(void)
{
    int rc = app_ultrasonic_cmd_1byte(ULTRA_CMD_EMIT, 0);
    int trans_rc = app_ultrasonic_cmd_1byte(ULTRA_CMD_TRANS, 0);
    return rc ? rc : trans_rc;
}
