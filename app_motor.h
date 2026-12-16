#ifndef APP_MOTOR_H_
#define APP_MOTOR_H_

#include "tl_common.h"

enum {
    APP_MOTOR_STOP = 0,
    APP_MOTOR_FORWARD = 1,
    APP_MOTOR_REVERSE = 2,
};

void app_motor_init(void);
void app_motor_stop(void);
/* STOP drives both outputs low. */
int app_motor_set(u8 direction);

#endif
