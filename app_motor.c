#include "app_motor.h"
#include "drivers.h"
#include "app_config.h"

#define MOTOR_REVERSAL_US 1000u

static u8 motor_running;
static u8 last_direction;
static u32 stopped_at;

void app_motor_stop(void)
{
    u8 irq = irq_disable();
    if (motor_running)
        stopped_at = clock_time();
    motor_running = 0;
    gpio_write(GPIO_MOTOR_FOR, 0);
    gpio_write(GPIO_MOTOR_REV, 0);
    irq_restore(irq);
}

void app_motor_init(void)
{
    app_motor_stop();
    gpio_set_func(GPIO_MOTOR_FOR, AS_GPIO);
    gpio_set_func(GPIO_MOTOR_REV, AS_GPIO);
    gpio_set_input_en(GPIO_MOTOR_FOR, 0);
    gpio_set_input_en(GPIO_MOTOR_REV, 0);
    gpio_set_output_en(GPIO_MOTOR_FOR, 1);
    gpio_set_output_en(GPIO_MOTOR_REV, 1);
}

int app_motor_set(u8 direction)
{
    if (direction > APP_MOTOR_REVERSE)
        return -1;
    if (motor_running && last_direction == direction)
        return 0;

    app_motor_stop();
    if (direction == APP_MOTOR_STOP)
        return 0;
    if (last_direction && last_direction != direction &&
        !clock_time_exceed(stopped_at, MOTOR_REVERSAL_US))
        sleep_us(MOTOR_REVERSAL_US);

    u8 irq = irq_disable();
    u16 pin = direction == APP_MOTOR_FORWARD ? GPIO_MOTOR_FOR : GPIO_MOTOR_REV;
    last_direction = direction;
    motor_running = 1;
    gpio_write(pin, 1);
    irq_restore(irq);
    return 0;
}

